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
// The same handler serves every transport.
char *json_api_handle(const char *request);

// ---- Transports ------------------------------------------------------------
esp_err_t usb_link_init(void);             // newline-delimited JSON on USB Serial/JTAG
esp_err_t http_api_init(void);             // canweb-style HTTP API, port 8090

// ---- Serial ports (serial_ports.c) -----------------------------------------
esp_err_t rs485_init(uint32_t baud);
int       rs485_write(const uint8_t *data, size_t len);
int       rs485_read(uint8_t *data, size_t max, uint32_t timeout_ms);
esp_err_t rs232_init(uint32_t baud);
int       rs232_write(const uint8_t *data, size_t len);
int       rs232_read(uint8_t *data, size_t max, uint32_t timeout_ms);

// ---- On-board SPI bus (onboard_spi.c) --------------------------------------
esp_err_t onboard_spi_init(void);          // bus up, all chip selects high

// ---- Ethernet (ethernet.c) -------------------------------------------------
esp_err_t eth_init(void);                  // W5500 + DHCP
cJSON    *eth_status(void);

// ---- microSD (sdcard.c) ----------------------------------------------------
typedef struct { uint32_t id; bool ext; uint8_t dlc; uint8_t data[8]; int64_t t_us; } sd_frame_t;
esp_err_t sdcard_init(void);               // mount FAT at /sdcard
esp_err_t sdlog_start(void);               // new /sdcard/canlogNNN.csv
void      sdlog_stop(void);
void      sdlog_frame(const sd_frame_t *f);  // called for every received CAN frame
cJSON    *sdcard_status(void);

// ---- LoRa (lora.c) ---------------------------------------------------------
typedef struct { uint32_t freq_hz; int sf; int bw_khz; int cr; int power_dbm; } lora_config_t;
typedef struct { uint8_t len; uint8_t data[255]; int rssi; float snr; } lora_packet_t;
esp_err_t lora_init(void);
esp_err_t lora_send(const uint8_t *data, size_t len);   // blocks until TxDone
int       lora_receive(lora_packet_t *out, int max);    // drain received packets
esp_err_t lora_configure(const lora_config_t *cfg);
cJSON    *lora_status(void);

// ---- Status LED (status_led.c) ---------------------------------------------
esp_err_t status_led_init(void);
void      status_led_set(uint8_t r, uint8_t g, uint8_t b);
