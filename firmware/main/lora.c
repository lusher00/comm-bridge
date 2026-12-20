// SX1262 LoRa radio, 915 MHz, point-to-point packets.
//
// Board facts (from the schematic):
//  - TCXO is always powered from the LoRa rail. DIO3 TCXO control is NOT used.
//  - DIO2 drives the PE4259 RF switch: SetDio2AsRfSwitchCtrl(1).
//  - DC-DC inductor fitted: regulator mode DC-DC.
//  - DIO1 is the interrupt line.
// Default link: SF7, 125 kHz, CR 4/5, 8-symbol preamble, CRC on, +22 dBm.
// Commands and opcodes from the SX1261/2 datasheet, section 13.
#include <string.h>
#include "board.h"
#include "ports.h"
#include "driver/spi_master.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#include "freertos/task.h"

static const char *TAG = "lora";

#define RX_QUEUE_LEN 16

enum {
    OP_SET_STANDBY = 0x80, OP_SET_RX = 0x82, OP_SET_TX = 0x83, OP_SET_RF_FREQ = 0x86,
    OP_CALIBRATE = 0x89, OP_SET_PKT_TYPE = 0x8A, OP_SET_MOD_PARAMS = 0x8B, OP_SET_PKT_PARAMS = 0x8C,
    OP_SET_TX_PARAMS = 0x8E, OP_SET_BUF_BASE = 0x8F, OP_SET_PA_CONFIG = 0x95, OP_SET_REGULATOR = 0x96,
    OP_CALIBRATE_IMAGE = 0x98, OP_SET_DIO2_RF_SW = 0x9D, OP_SET_DIO_IRQ = 0x08, OP_CLR_IRQ = 0x02,
    OP_GET_STATUS = 0xC0, OP_GET_IRQ = 0x12, OP_GET_RX_BUF = 0x13, OP_GET_PKT_STATUS = 0x14,
    OP_WRITE_REG = 0x0D, OP_READ_REG = 0x1D, OP_WRITE_BUF = 0x0E, OP_READ_BUF = 0x1E,
};
enum { IRQ_TX_DONE = 1 << 0, IRQ_RX_DONE = 1 << 1, IRQ_CRC_ERR = 1 << 6, IRQ_TIMEOUT = 1 << 9 };

static spi_device_handle_t s_dev;
static SemaphoreHandle_t s_lock, s_txdone;
static TaskHandle_t s_irq_task;
static QueueHandle_t s_rxq;
static lora_config_t s_cfg = { .freq_hz = 915000000, .sf = 7, .bw_khz = 125, .cr = 5, .power_dbm = 22 };
static uint32_t s_tx, s_rx, s_crc_err;
static bool s_ok;

static esp_err_t wait_busy(void)
{
    for (int i = 0; i < 100; i++) {
        if (!gpio_get_level(PIN_LORA_BUSY)) return ESP_OK;
        vTaskDelay(1);
    }
    return ESP_ERR_TIMEOUT;
}

// One SPI transaction: tx bytes out, the same number of bytes back into rx (may be NULL).
static esp_err_t xfer(const uint8_t *tx, uint8_t *rx, size_t n)
{
    esp_err_t err = wait_busy();
    if (err != ESP_OK) return err;
    spi_transaction_t t = { .length = n * 8, .tx_buffer = tx, .rx_buffer = rx };
    return spi_device_transmit(s_dev, &t);
}

static esp_err_t cmd(uint8_t op, const uint8_t *args, size_t n)
{
    uint8_t buf[16];
    if (n + 1 > sizeof buf) return ESP_ERR_INVALID_SIZE;
    buf[0] = op;
    if (n) memcpy(buf + 1, args, n);
    return xfer(buf, NULL, n + 1);
}
#define CMD(op, ...) cmd(op, (const uint8_t[]){ __VA_ARGS__ }, sizeof((const uint8_t[]){ __VA_ARGS__ }))

static esp_err_t write_reg(uint16_t addr, uint8_t v) { return CMD(OP_WRITE_REG, addr >> 8, addr & 0xFF, v); }

static uint8_t read_reg(uint16_t addr)
{
    uint8_t tx[5] = { OP_READ_REG, addr >> 8, addr & 0xFF, 0, 0 }, rx[5] = {0};
    xfer(tx, rx, 5);
    return rx[4];
}

static uint16_t get_irq(void)
{
    uint8_t tx[4] = { OP_GET_IRQ, 0, 0, 0 }, rx[4] = {0};
    xfer(tx, rx, 4);
    return rx[2] << 8 | rx[3];
}

static uint8_t bw_code(int khz)
{
    switch (khz) {
    case 7: return 0x00;  case 10: return 0x08; case 15: return 0x01; case 20: return 0x09;
    case 31: return 0x02; case 41: return 0x0A; case 62: return 0x03; case 125: return 0x04;
    case 250: return 0x05; case 500: return 0x06; default: return 0xFF;
    }
}

static esp_err_t start_rx(void) { return CMD(OP_SET_RX, 0xFF, 0xFF, 0xFF); }   // continuous

static esp_err_t set_packet_params(uint8_t payload_len)
{
    // preamble 8, explicit header, payload length, CRC on, standard IQ
    return CMD(OP_SET_PKT_PARAMS, 0x00, 0x08, 0x00, payload_len, 0x01, 0x00);
}

static esp_err_t apply_config(void)
{
    uint8_t bw = bw_code(s_cfg.bw_khz);
    if (bw == 0xFF || s_cfg.sf < 5 || s_cfg.sf > 12 || s_cfg.cr < 5 || s_cfg.cr > 8 ||
        s_cfg.power_dbm < -9 || s_cfg.power_dbm > 22 || s_cfg.freq_hz < 902000000 || s_cfg.freq_hz > 928000000)
        return ESP_ERR_INVALID_ARG;   // US 915 band only: the matching network is built for it
    esp_err_t err = CMD(OP_SET_STANDBY, 0x00);
    uint32_t frf = (uint32_t)(((uint64_t)s_cfg.freq_hz << 25) / 32000000ULL);
    if (!err) err = CMD(OP_SET_RF_FREQ, frf >> 24, frf >> 16, frf >> 8, frf);
    // Low data rate optimisation when a symbol is longer than 16 ms
    uint32_t sym_us = (1000u << s_cfg.sf) / s_cfg.bw_khz;
    if (!err) err = CMD(OP_SET_MOD_PARAMS, s_cfg.sf, bw, s_cfg.cr - 4, sym_us > 16000 ? 1 : 0);
    if (!err) err = CMD(OP_SET_TX_PARAMS, (uint8_t)s_cfg.power_dbm, 0x04);   // 200 us ramp
    if (!err) err = set_packet_params(255);
    if (!err) err = start_rx();
    return err;
}

static void IRAM_ATTR dio1_isr(void *arg)
{
    BaseType_t woken = pdFALSE;
    vTaskNotifyGiveFromISR(s_irq_task, &woken);
    if (woken) portYIELD_FROM_ISR();
}

static void irq_task(void *arg)
{
    for (;;) {
        ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(1000));
        if (!gpio_get_level(PIN_LORA_DIO1)) continue;
        xSemaphoreTake(s_lock, portMAX_DELAY);
        uint16_t irq = get_irq();
        CMD(OP_CLR_IRQ, 0xFF, 0xFF);
        if (irq & IRQ_RX_DONE) {
            if (irq & IRQ_CRC_ERR) {
                s_crc_err++;
            } else {
                uint8_t tx[4] = { OP_GET_RX_BUF, 0, 0, 0 }, rx[4] = {0};
                xfer(tx, rx, 4);
                lora_packet_t p = { .len = rx[2] };
                uint8_t start = rx[3];
                uint8_t ptx[3 + 255] = { OP_READ_BUF, start, 0 }, prx[3 + 255];
                xfer(ptx, prx, 3 + p.len);
                memcpy(p.data, prx + 3, p.len);
                uint8_t stx[5] = { OP_GET_PKT_STATUS, 0, 0, 0, 0 }, srx[5] = {0};
                xfer(stx, srx, 5);
                p.rssi = -(int)srx[2] / 2;
                p.snr = (int8_t)srx[3] / 4.0f;
                s_rx++;
                if (xQueueSend(s_rxq, &p, 0) != pdTRUE) {   // full: drop the oldest
                    lora_packet_t old;
                    xQueueReceive(s_rxq, &old, 0);
                    xQueueSend(s_rxq, &p, 0);
                }
            }
        }
        if (irq & (IRQ_TX_DONE | IRQ_TIMEOUT)) {
            if (irq & IRQ_TX_DONE) s_tx++;
            set_packet_params(255);
            start_rx();
            xSemaphoreGive(s_txdone);
        }
        xSemaphoreGive(s_lock);
    }
}

esp_err_t lora_init(void)
{
    gpio_set_direction(PIN_LORA_BUSY, GPIO_MODE_INPUT);
    gpio_set_direction(PIN_LORA_DIO1, GPIO_MODE_INPUT);
    gpio_set_level(PIN_LORA_NRST, 0);
    gpio_set_direction(PIN_LORA_NRST, GPIO_MODE_OUTPUT);
    vTaskDelay(pdMS_TO_TICKS(2));
    gpio_set_level(PIN_LORA_NRST, 1);
    vTaskDelay(pdMS_TO_TICKS(10));

    spi_device_interface_config_t dev = {
        .mode = 0, .clock_speed_hz = 8 * 1000 * 1000, .spics_io_num = PIN_LORA_NSS, .queue_size = 2,
    };
    esp_err_t err = spi_bus_add_device(ONBOARD_SPI_HOST, &dev, &s_dev);
    if (err != ESP_OK) return err;

    // GetStatus: chip mode in bits 6:4, STBY_RC (2) after reset.
    uint8_t tx[2] = { OP_GET_STATUS, 0 }, rx[2] = {0};
    if ((err = xfer(tx, rx, 2)) != ESP_OK) return err;
    if (((rx[1] >> 4) & 7) != 2) { ESP_LOGE(TAG, "no SX1262 (status 0x%02x)", rx[1]); return ESP_ERR_NOT_FOUND; }

    err = CMD(OP_SET_STANDBY, 0x00);
    if (!err) err = CMD(OP_SET_REGULATOR, 0x01);                  // DC-DC
    if (!err) err = CMD(OP_SET_DIO2_RF_SW, 0x01);                 // DIO2 drives the RF switch
    if (!err) err = CMD(OP_CALIBRATE, 0x7F);                      // all blocks, TCXO already running
    if (!err) vTaskDelay(pdMS_TO_TICKS(5));
    if (!err) err = CMD(OP_SET_PKT_TYPE, 0x01);                   // LoRa
    if (!err) err = CMD(OP_CALIBRATE_IMAGE, 0xE1, 0xE9);          // 902-928 MHz
    if (!err) err = CMD(OP_SET_PA_CONFIG, 0x04, 0x07, 0x00, 0x01);  // SX1262 +22 dBm table
    // Errata 15.2: improve resistance to antenna mismatch (TxClampConfig)
    if (!err) err = write_reg(0x08D8, read_reg(0x08D8) | 0x1E);
    if (!err) err = CMD(OP_SET_BUF_BASE, 0x00, 0x00);
    uint16_t mask = IRQ_TX_DONE | IRQ_RX_DONE | IRQ_CRC_ERR | IRQ_TIMEOUT;
    if (!err) err = CMD(OP_SET_DIO_IRQ, mask >> 8, mask, mask >> 8, mask, 0, 0, 0, 0);   // all on DIO1
    if (err) return err;

    s_lock = xSemaphoreCreateMutex();
    s_txdone = xSemaphoreCreateBinary();
    s_rxq = xQueueCreate(RX_QUEUE_LEN, sizeof(lora_packet_t));
    xTaskCreate(irq_task, "lora_irq", 4096, NULL, 9, &s_irq_task);
    gpio_set_intr_type(PIN_LORA_DIO1, GPIO_INTR_POSEDGE);
    gpio_isr_handler_add(PIN_LORA_DIO1, dio1_isr, NULL);

    if ((err = apply_config()) != ESP_OK) return err;
    s_ok = true;
    return ESP_OK;
}

esp_err_t lora_send(const uint8_t *data, size_t len)
{
    if (!s_ok) return ESP_ERR_INVALID_STATE;
    if (len == 0 || len > 255) return ESP_ERR_INVALID_SIZE;
    xSemaphoreTake(s_lock, portMAX_DELAY);
    xSemaphoreTake(s_txdone, 0);
    uint8_t buf[2 + 255] = { OP_WRITE_BUF, 0x00 };
    memcpy(buf + 2, data, len);
    esp_err_t err = CMD(OP_SET_STANDBY, 0x00);
    if (!err) err = xfer(buf, NULL, 2 + len);
    if (!err) err = set_packet_params(len);
    if (!err) err = CMD(OP_SET_TX, 0x00, 0x00, 0x00);             // no timeout; TxDone ends it
    xSemaphoreGive(s_lock);
    if (err) return err;
    // Longest packet (255 bytes, SF12, 125 kHz) is about 10 s on air.
    return xSemaphoreTake(s_txdone, pdMS_TO_TICKS(12000)) == pdTRUE ? ESP_OK : ESP_ERR_TIMEOUT;
}

int lora_receive(lora_packet_t *out, int max)
{
    int n = 0;
    while (s_rxq && n < max && xQueueReceive(s_rxq, &out[n], 0) == pdTRUE) n++;
    return n;
}

esp_err_t lora_configure(const lora_config_t *cfg)
{
    if (!s_ok) return ESP_ERR_INVALID_STATE;
    xSemaphoreTake(s_lock, portMAX_DELAY);
    lora_config_t old = s_cfg;
    s_cfg = *cfg;
    esp_err_t err = apply_config();
    if (err) { s_cfg = old; apply_config(); }
    xSemaphoreGive(s_lock);
    return err;
}

cJSON *lora_status(void)
{
    cJSON *o = cJSON_CreateObject();
    cJSON_AddBoolToObject(o, "present", s_ok);
    cJSON_AddNumberToObject(o, "freq_hz", s_cfg.freq_hz);
    cJSON_AddNumberToObject(o, "sf", s_cfg.sf);
    cJSON_AddNumberToObject(o, "bw_khz", s_cfg.bw_khz);
    cJSON_AddNumberToObject(o, "cr", s_cfg.cr);
    cJSON_AddNumberToObject(o, "power_dbm", s_cfg.power_dbm);
    cJSON_AddNumberToObject(o, "tx", s_tx);
    cJSON_AddNumberToObject(o, "rx", s_rx);
    cJSON_AddNumberToObject(o, "crc_errors", s_crc_err);
    cJSON_AddNumberToObject(o, "queued", s_rxq ? uxQueueMessagesWaiting(s_rxq) : 0);
    return o;
}
