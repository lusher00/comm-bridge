// JSON link on USB Serial/JTAG: one request per line in, one response per
// line out. Log output shares this port; responses are the lines that start
// with '{' or '['. A dedicated USB interface (gs_usb + CDC on the OTG
// controller) replaces this later.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "ports.h"
#include "driver/usb_serial_jtag.h"
#include "driver/usb_serial_jtag_vfs.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#define LINE_MAX_LEN 512

static void usb_task(void *arg)
{
    static char line[LINE_MAX_LEN];
    size_t n = 0;
    bool overflow = false;
    for (;;) {
        char ch;
        if (usb_serial_jtag_read_bytes(&ch, 1, portMAX_DELAY) != 1) continue;
        if (ch != '\n' && ch != '\r') {
            if (n < sizeof line - 1) line[n++] = ch; else overflow = true;
            continue;
        }
        if (n == 0 && !overflow) continue;
        line[n] = 0;
        char *resp = overflow ? strdup("{\"error\":\"line too long\"}") : json_api_handle(line);
        if (resp) { printf("%s\n", resp); fflush(stdout); free(resp); }
        n = 0; overflow = false;
    }
}

esp_err_t usb_link_init(void)
{
    usb_serial_jtag_driver_config_t cfg = { .rx_buffer_size = 1024, .tx_buffer_size = 4096 };
    esp_err_t err = usb_serial_jtag_driver_install(&cfg);
    if (err != ESP_OK) return err;
    usb_serial_jtag_vfs_use_driver();      // stdout (logs and responses) through the driver
    xTaskCreate(usb_task, "usb_link", 6144, NULL, 5, NULL);
    return ESP_OK;
}
