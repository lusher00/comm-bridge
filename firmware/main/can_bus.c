// CAN side: TWAI node, per-ID statistics and a ring log.
// This is the firmware counterpart of canweb/bus.py (Robust-IO/tools/canweb):
// snapshot() and log_rows() return the same JSON shapes.
#include <string.h>
#include "board.h"
#include "ports.h"
#include "esp_twai.h"
#include "esp_twai_onchip.h"
#include "esp_timer.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#include "freertos/task.h"

#define MAX_IDS   128
#define LOG_SIZE  512

static const char *TAG = "can";

typedef struct { uint32_t id; bool ext; uint8_t dlc; uint8_t data[8]; int64_t t_us; } frame_t;

typedef struct {
    bool used; uint32_t id; bool ext; uint8_t dlc; uint8_t data[8];
    uint32_t count; int64_t last, changed; float period;   // period: smoothed seconds between frames
} id_stat_t;

static twai_node_handle_t s_node;
static QueueHandle_t s_rxq;
static SemaphoreHandle_t s_lock, s_txlock;
static id_stat_t s_stats[MAX_IDS];
static frame_t s_log[LOG_SIZE];
static uint32_t s_log_head, s_log_count;
static uint32_t s_rx, s_tx, s_errors, s_bitrate;
static int64_t s_started;

static bool IRAM_ATTR on_rx(twai_node_handle_t h, const twai_rx_done_event_data_t *e, void *ctx)
{
    frame_t f = {0};
    twai_frame_t rx = { .buffer = f.data, .buffer_len = sizeof f.data };
    BaseType_t woken = pdFALSE;
    if (twai_node_receive_from_isr(h, &rx) == ESP_OK) {
        f.id = rx.header.id; f.ext = rx.header.ide;
        f.dlc = rx.header.dlc > 8 ? 8 : rx.header.dlc;
        f.t_us = esp_timer_get_time();
        xQueueSendFromISR(s_rxq, &f, &woken);
    }
    return woken == pdTRUE;
}

static bool IRAM_ATTR on_error(twai_node_handle_t h, const twai_error_event_data_t *e, void *ctx)
{
    s_errors++;
    return false;
}

static bool IRAM_ATTR on_state(twai_node_handle_t h, const twai_state_change_event_data_t *e, void *ctx)
{
    return false;   // bus-off recovery is handled in rx_task
}

static void rx_task(void *arg)
{
    frame_t f;
    for (;;) {
        if (xQueueReceive(s_rxq, &f, pdMS_TO_TICKS(500)) != pdTRUE) {
            twai_node_status_t st;
            if (twai_node_get_info(s_node, &st, NULL) == ESP_OK && st.state == TWAI_ERROR_BUS_OFF) {
                ESP_LOGW(TAG, "bus off, recovering");
                twai_node_recover(s_node);
            }
            continue;
        }
        xSemaphoreTake(s_lock, portMAX_DELAY);
        s_rx++;
        id_stat_t *s = NULL, *free_slot = NULL;
        for (int i = 0; i < MAX_IDS; i++) {
            if (s_stats[i].used && s_stats[i].id == f.id && s_stats[i].ext == f.ext) { s = &s_stats[i]; break; }
            if (!s_stats[i].used && !free_slot) free_slot = &s_stats[i];
        }
        if (!s && free_slot) {
            s = free_slot;
            *s = (id_stat_t){ .used = true, .id = f.id, .ext = f.ext, .last = f.t_us, .changed = f.t_us };
        }
        if (s) {
            if (s->dlc != f.dlc || memcmp(s->data, f.data, f.dlc)) s->changed = f.t_us;
            memcpy(s->data, f.data, sizeof s->data);
            s->dlc = f.dlc;
            if (s->count++) {
                float dt = (f.t_us - s->last) / 1e6f;
                s->period = s->period == 0 ? dt : 0.8f * s->period + 0.2f * dt;
            }
            s->last = f.t_us;
        }
        s_log[s_log_head] = f;
        s_log_head = (s_log_head + 1) % LOG_SIZE;
        if (s_log_count < LOG_SIZE) s_log_count++;
        xSemaphoreGive(s_lock);
        sd_frame_t sf = { .id = f.id, .ext = f.ext, .dlc = f.dlc, .t_us = f.t_us };
        memcpy(sf.data, f.data, sizeof sf.data);
        sdlog_frame(&sf);
    }
}

esp_err_t can_bus_init(uint32_t bitrate)
{
    s_bitrate = bitrate;
    s_started = esp_timer_get_time();
    s_lock = xSemaphoreCreateMutex();
    s_txlock = xSemaphoreCreateMutex();
    s_rxq = xQueueCreate(64, sizeof(frame_t));

    twai_onchip_node_config_t cfg = {
        .io_cfg = { .tx = PIN_CAN_TX, .rx = PIN_CAN_RX, .quanta_clk_out = -1, .bus_off_indicator = -1 },
        .bit_timing = { .bitrate = bitrate },
        .fail_retry_cnt = 3,          // do not retransmit forever on an empty bus
        .tx_queue_depth = 8,
    };
    esp_err_t err = twai_new_node_onchip(&cfg, &s_node);
    if (err != ESP_OK) return err;
    twai_event_callbacks_t cbs = { .on_rx_done = on_rx, .on_error = on_error, .on_state_change = on_state };
    err = twai_node_register_event_callbacks(s_node, &cbs, NULL);
    if (err != ESP_OK) return err;
    err = twai_node_enable(s_node);
    if (err != ESP_OK) return err;
    xTaskCreate(rx_task, "can_rx", 4096, NULL, 10, NULL);
    return ESP_OK;
}

esp_err_t can_bus_send(uint32_t id, const uint8_t *data, size_t len, bool ext)
{
    if (!s_node) return ESP_ERR_INVALID_STATE;
    if (len > 8) return ESP_ERR_INVALID_SIZE;
    // The driver queues a pointer to the frame, so it must outlive the
    // transmission. One static frame, one sender at a time.
    static uint8_t buf[8];
    static twai_frame_t tx;
    xSemaphoreTake(s_txlock, portMAX_DELAY);
    memcpy(buf, data, len);
    tx = (twai_frame_t){ .header = { .id = id, .dlc = len, .ide = ext }, .buffer = buf, .buffer_len = len };
    esp_err_t err = twai_node_transmit(s_node, &tx, 100);
    if (err == ESP_OK) err = twai_node_transmit_wait_all_done(s_node, 200);
    if (err == ESP_OK) s_tx++;
    xSemaphoreGive(s_txlock);
    return err;
}

void can_bus_clear_stats(void)
{
    xSemaphoreTake(s_lock, portMAX_DELAY);
    memset(s_stats, 0, sizeof s_stats);
    s_rx = s_tx = s_errors = 0;
    s_started = esp_timer_get_time();
    xSemaphoreGive(s_lock);
}

static void hex_spaced(const uint8_t *d, int n, char *out)   // "01 02 ff", as bytes.hex(" ")
{
    static const char H[] = "0123456789abcdef";
    char *p = out;
    for (int i = 0; i < n; i++) { if (i) *p++ = ' '; *p++ = H[d[i] >> 4]; *p++ = H[d[i] & 15]; }
    *p = 0;
}

cJSON *can_bus_snapshot(void)
{
    char hex[3 * 8 + 1];
    int64_t now = esp_timer_get_time();
    cJSON *root = cJSON_CreateObject();
    cJSON_AddStringToObject(root, "interface", "twai");
    cJSON_AddStringToObject(root, "channel", "can0");
    cJSON_AddNumberToObject(root, "bitrate", s_bitrate);
    cJSON *ids = cJSON_CreateArray();
    xSemaphoreTake(s_lock, portMAX_DELAY);
    cJSON_AddNumberToObject(root, "rx", s_rx);
    cJSON_AddNumberToObject(root, "tx", s_tx);
    cJSON_AddNumberToObject(root, "errors", s_errors);
    cJSON_AddNumberToObject(root, "uptime", (now - s_started) / 1e6);
    cJSON_AddStringToObject(root, "dbc", "");          // DBC decoding stays on the host
    // canweb sorts by id; insertion sort into the array keeps that
    for (int i = 0; i < MAX_IDS; i++) {
        id_stat_t *s = &s_stats[i];
        if (!s->used) continue;
        cJSON *o = cJSON_CreateObject();
        hex_spaced(s->data, s->dlc, hex);
        cJSON_AddNumberToObject(o, "id", s->id);
        cJSON_AddBoolToObject(o, "ext", s->ext);
        cJSON_AddNumberToObject(o, "dlc", s->dlc);
        cJSON_AddStringToObject(o, "data", hex);
        cJSON_AddNumberToObject(o, "count", s->count);
        cJSON_AddNumberToObject(o, "rate", s->period > 0 ? 1.0 / s->period : 0.0);
        cJSON_AddNumberToObject(o, "age", (now - s->last) / 1e6);
        cJSON_AddNumberToObject(o, "changed", (now - s->changed) / 1e6);
        cJSON_AddNullToObject(o, "decoded");
        int pos = 0, n = cJSON_GetArraySize(ids);
        while (pos < n && cJSON_GetObjectItem(cJSON_GetArrayItem(ids, pos), "id")->valuedouble <= s->id) pos++;
        cJSON_InsertItemInArray(ids, pos, o);
    }
    xSemaphoreGive(s_lock);
    cJSON_AddItemToObject(root, "ids", ids);
    return root;
}

cJSON *can_bus_log_rows(int limit)
{
    char hex[3 * 8 + 1];
    cJSON *rows = cJSON_CreateArray();
    xSemaphoreTake(s_lock, portMAX_DELAY);
    if (limit < 0 || (uint32_t)limit > s_log_count) limit = s_log_count;
    for (int i = limit; i > 0; i--) {
        frame_t *f = &s_log[(s_log_head + LOG_SIZE - i) % LOG_SIZE];
        cJSON *o = cJSON_CreateObject();
        hex_spaced(f->data, f->dlc, hex);
        cJSON_AddNumberToObject(o, "t", f->t_us / 1e6);   // seconds since boot until there is a wall clock
        cJSON_AddNumberToObject(o, "id", f->id);
        cJSON_AddBoolToObject(o, "ext", f->ext);
        cJSON_AddStringToObject(o, "data", hex);
        cJSON_AddItemToArray(rows, o);
    }
    xSemaphoreGive(s_lock);
    return rows;
}
