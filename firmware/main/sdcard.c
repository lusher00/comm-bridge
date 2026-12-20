// microSD on the on-board SPI bus, FAT at /sdcard, CAN traffic log.
// Log format is canweb's CSV: time,id_hex,ext,dlc,data_hex. Time is seconds
// since boot until there is a wall clock (SNTP).
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#include "board.h"
#include "ports.h"
#include "esp_vfs_fat.h"
#include "driver/sdspi_host.h"
#include "sdmmc_cmd.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"

#define MOUNT "/sdcard"

static const char *TAG = "sd";
static sdmmc_card_t *s_card;
static QueueHandle_t s_q;
static volatile bool s_logging;
static char s_path[32];
static uint32_t s_logged, s_dropped;

esp_err_t sdcard_init(void)
{
    // No card-detect pin on this board: a missing card shows as a mount failure.
    sdmmc_host_t host = SDSPI_HOST_DEFAULT();
    host.slot = ONBOARD_SPI_HOST;
    sdspi_device_config_t slot = SDSPI_DEVICE_CONFIG_DEFAULT();
    slot.gpio_cs = PIN_SD_CS;
    slot.host_id = ONBOARD_SPI_HOST;
    esp_vfs_fat_sdmmc_mount_config_t mcfg = {
        .format_if_mount_failed = false, .max_files = 4, .allocation_unit_size = 16 * 1024,
    };
    esp_err_t err = esp_vfs_fat_sdspi_mount(MOUNT, &host, &slot, &mcfg, &s_card);
    if (err == ESP_OK) sdmmc_card_print_info(stdout, s_card);
    return err;
}

static void log_task(void *arg)
{
    FILE *f = NULL;
    sd_frame_t fr;
    TickType_t last_sync = xTaskGetTickCount();
    for (;;) {
        bool got = xQueueReceive(s_q, &fr, pdMS_TO_TICKS(250)) == pdTRUE;
        if (s_logging && !f) {
            f = fopen(s_path, "a");
            if (!f) { ESP_LOGE(TAG, "open %s failed", s_path); s_logging = false; }
            else if (ftell(f) == 0) fputs("time,id_hex,ext,dlc,data_hex\n", f);
        }
        if (!s_logging && f) { fclose(f); f = NULL; }
        if (got && f) {
            fprintf(f, "%.6f,%lX,%d,%d,", fr.t_us / 1e6, (unsigned long)fr.id, fr.ext, fr.dlc);
            for (int i = 0; i < fr.dlc; i++) fprintf(f, "%02x", fr.data[i]);
            fputc('\n', f);
            s_logged++;
        }
        if (f && xTaskGetTickCount() - last_sync > pdMS_TO_TICKS(1000)) {   // bound loss on power cut to ~1 s
            fflush(f); fsync(fileno(f));
            last_sync = xTaskGetTickCount();
        }
    }
}

void sdlog_frame(const sd_frame_t *fr)
{
    if (!s_logging || !s_q) return;
    if (xQueueSend(s_q, fr, 0) != pdTRUE) s_dropped++;
}

esp_err_t sdlog_start(void)
{
    if (!s_card) return ESP_ERR_INVALID_STATE;
    if (!s_q) {
        s_q = xQueueCreate(256, sizeof(sd_frame_t));
        xTaskCreate(log_task, "sdlog", 4096, NULL, 4, NULL);
    }
    // canlog000.csv, canlog001.csv, ... first unused name
    for (int i = 0; i < 1000; i++) {
        struct stat st;
        snprintf(s_path, sizeof s_path, MOUNT "/canlog%03d.csv", i);
        if (stat(s_path, &st) != 0) break;
    }
    s_logged = s_dropped = 0;
    s_logging = true;
    return ESP_OK;
}

void sdlog_stop(void) { s_logging = false; }

cJSON *sdcard_status(void)
{
    cJSON *o = cJSON_CreateObject();
    cJSON_AddBoolToObject(o, "mounted", s_card != NULL);
    if (s_card) {
        cJSON_AddNumberToObject(o, "size_mb", (double)s_card->csd.capacity * s_card->csd.sector_size / (1024 * 1024));
        uint64_t total = 0, free_b = 0;
        if (esp_vfs_fat_info(MOUNT, &total, &free_b) == ESP_OK) cJSON_AddNumberToObject(o, "free_mb", free_b / (1024.0 * 1024));
    }
    cJSON_AddBoolToObject(o, "logging", s_logging);
    cJSON_AddStringToObject(o, "file", s_logging ? s_path : "");
    cJSON_AddNumberToObject(o, "logged", s_logged);
    cJSON_AddNumberToObject(o, "dropped", s_dropped);
    return o;
}
