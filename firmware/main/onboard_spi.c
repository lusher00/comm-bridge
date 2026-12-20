// On-board SPI bus (SPI2) and its three devices: SX1262, W5500, microSD.
// Stubs: the bus comes up, every chip select idles high, and LoRa and
// Ethernet are probed so bring-up shows whether each chip answers.
#include <string.h>
#include "board.h"
#include "ports.h"
#include "driver/spi_master.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#define ONBOARD_SPI SPI2_HOST

static const char *TAG = "spi";
static spi_device_handle_t s_lora, s_eth;

esp_err_t onboard_spi_init(void)
{
    // Chip selects high before the bus starts, so no device sees a stray clock.
    const gpio_num_t cs[] = { PIN_LORA_NSS, PIN_ETH_CS, PIN_SD_CS };
    for (int i = 0; i < 3; i++) {
        gpio_set_level(cs[i], 1);
        gpio_set_direction(cs[i], GPIO_MODE_OUTPUT);
    }
    spi_bus_config_t bus = {
        .mosi_io_num = PIN_SPI_MOSI, .miso_io_num = PIN_SPI_MISO, .sclk_io_num = PIN_SPI_SCK,
        .quadwp_io_num = -1, .quadhd_io_num = -1,
    };
    return spi_bus_initialize(ONBOARD_SPI, &bus, SPI_DMA_CH_AUTO);
}

static esp_err_t add_device(gpio_num_t cs, int hz, spi_device_handle_t *out)
{
    spi_device_interface_config_t dev = { .mode = 0, .clock_speed_hz = hz, .spics_io_num = cs, .queue_size = 2 };
    return spi_bus_add_device(ONBOARD_SPI, &dev, out);
}

// ---- LoRa: SX1262 ----------------------------------------------------------
// Board facts the driver must respect:
//  - TCXO is always powered. Do NOT enable DIO3 TCXO control.
//  - DIO2 drives the RF switch: SetDio2AsRfSwitchCtrl(1).
//  - DC-DC fitted: SetRegulatorMode(DC-DC).
// TODO: radio driver (point-to-point link between two bridges).
esp_err_t lora_init(void)
{
    gpio_set_direction(PIN_LORA_BUSY, GPIO_MODE_INPUT);
    gpio_set_direction(PIN_LORA_DIO1, GPIO_MODE_INPUT);
    gpio_set_level(PIN_LORA_NRST, 0);
    gpio_set_direction(PIN_LORA_NRST, GPIO_MODE_OUTPUT);
    vTaskDelay(pdMS_TO_TICKS(2));
    gpio_set_level(PIN_LORA_NRST, 1);
    for (int i = 0; i < 50 && gpio_get_level(PIN_LORA_BUSY); i++) vTaskDelay(pdMS_TO_TICKS(1));
    if (gpio_get_level(PIN_LORA_BUSY)) return ESP_ERR_TIMEOUT;

    esp_err_t err = add_device(PIN_LORA_NSS, 8 * 1000 * 1000, &s_lora);
    if (err != ESP_OK) return err;
    // GetStatus (0xC0): chip mode in bits 6:4. After reset: STBY_RC (2).
    uint8_t tx[2] = { 0xC0, 0x00 }, rx[2] = { 0 };
    spi_transaction_t t = { .length = 16, .tx_buffer = tx, .rx_buffer = rx };
    err = spi_device_transmit(s_lora, &t);
    if (err != ESP_OK) return err;
    ESP_LOGI(TAG, "SX1262 status 0x%02x", rx[1]);
    return ((rx[1] >> 4) & 7) == 2 ? ESP_OK : ESP_ERR_NOT_FOUND;
}

// ---- Ethernet: W5500 -------------------------------------------------------
// TODO: replace with the esp_eth driver (espressif/w5500 component from the
// registry; the SPI Ethernet drivers are no longer inside ESP-IDF 6) + netif.
esp_err_t eth_init(void)
{
    gpio_set_direction(PIN_ETH_INT, GPIO_MODE_INPUT);
    esp_err_t err = add_device(PIN_ETH_CS, 8 * 1000 * 1000, &s_eth);
    if (err != ESP_OK) return err;
    // Read VERSIONR (common block, address 0x0039). A W5500 answers 0x04.
    uint8_t tx[4] = { 0x00, 0x39, 0x00, 0x00 }, rx[4] = { 0 };
    spi_transaction_t t = { .length = 32, .tx_buffer = tx, .rx_buffer = rx };
    err = spi_device_transmit(s_eth, &t);
    if (err != ESP_OK) return err;
    ESP_LOGI(TAG, "W5500 version 0x%02x", rx[3]);
    return rx[3] == 0x04 ? ESP_OK : ESP_ERR_NOT_FOUND;
}

// ---- microSD ---------------------------------------------------------------
// TODO: esp_vfs_fat_sdspi_mount() on ONBOARD_SPI with PIN_SD_CS, then bus
// traffic logging. No card-detect pin on this board.
esp_err_t sdcard_init(void)
{
    return ESP_ERR_NOT_SUPPORTED;
}
