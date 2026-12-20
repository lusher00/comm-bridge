#include "board.h"
#include "ports.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "esp_event.h"
#include "nvs_flash.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "main";

#define TRY(call) do { esp_err_t e_ = (call); \
    ESP_LOGI(TAG, "%-28s %s", #call, esp_err_to_name(e_)); if (e_ != ESP_OK) failed++; } while (0)

void app_main(void)
{
    int failed = 0;
    esp_err_t err = nvs_flash_init();
    if (err == ESP_ERR_NVS_NO_FREE_PAGES || err == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        nvs_flash_erase();
        nvs_flash_init();
    }
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    ESP_ERROR_CHECK(gpio_install_isr_service(0));   // W5500 INT and SX1262 DIO1

    TRY(status_led_init());
    status_led_set(16, 8, 0);              // amber while starting

    TRY(can_bus_init(CAN_DEFAULT_BITRATE));
    TRY(rs485_init(115200));
    TRY(rs232_init(115200));
    TRY(onboard_spi_init());
    TRY(lora_init());
    TRY(eth_init());
    TRY(sdcard_init());
    TRY(http_api_init());
    TRY(usb_link_init());

    // Green: everything answered. Blue: running with something missing.
    if (failed) status_led_set(0, 0, 16); else status_led_set(0, 16, 0);
    ESP_LOGI(TAG, "comm-bridge up, %d init step(s) failed", failed);
}
