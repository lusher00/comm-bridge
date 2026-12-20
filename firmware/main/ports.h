// One entry point per peripheral. Each *_init() logs and returns an error
// rather than aborting, so the board comes up with whatever is fitted.
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "esp_err.h"
#include "cJSON.h"

// ---- CAN (can_bus.c) -------------------------------------------------------
esp_err_t can_bus_init(uint32_t bitrate);
esp_err_t can_bus_send(uint32_t id, const uint8_t *data, size_t len, bool ext);
void      can_bus_clear_stats(void);
cJSON    *can_bus_snapshot(void);          // same shape as canweb GET /api/bus
cJSON    *can_bus_log_rows(int limit);     // same shape as canweb GET /api/log

// ---- JSON interface (json_api.c) -------------------------------------------
// One request object in, one response object out (malloc'd, caller frees).
// The same handler serves every transport (USB now; TCP/HTTP/MQTT later).
char *json_api_handle(const char *request);

// ---- USB link (usb_link.c): newline-delimited JSON on USB Serial/JTAG -------
esp_err_t usb_link_init(void);

// ---- Serial ports (serial_ports.c) -----------------------------------------
esp_err_t rs485_init(uint32_t baud);
int       rs485_write(const uint8_t *data, size_t len);
int       rs485_read(uint8_t *data, size_t max, uint32_t timeout_ms);
esp_err_t rs232_init(uint32_t baud);
int       rs232_write(const uint8_t *data, size_t len);
int       rs232_read(uint8_t *data, size_t max, uint32_t timeout_ms);

// ---- On-board SPI bus and its three devices (onboard_spi.c) ----------------
esp_err_t onboard_spi_init(void);          // bus up, all chip selects high
esp_err_t lora_init(void);                 // stub: reset + probe SX1262
esp_err_t eth_init(void);                  // stub: probe W5500 version register
esp_err_t sdcard_init(void);               // stub: not mounted yet

// ---- Status LED (status_led.c) ---------------------------------------------
esp_err_t status_led_init(void);
void      status_led_set(uint8_t r, uint8_t g, uint8_t b);
