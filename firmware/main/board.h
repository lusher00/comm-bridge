// comm-bridge rev A pin map. Source of truth: docs/pinmap.md (from the schematic).
// Change both together.
#pragma once
#include "driver/gpio.h"

#define PIN_BOOT        GPIO_NUM_0

// mikroBUS socket
#define PIN_MB_AN       GPIO_NUM_1
#define PIN_MB_PWM      GPIO_NUM_2
#define PIN_MB_INT      GPIO_NUM_4
#define PIN_MB_RST      GPIO_NUM_5
#define PIN_MB_CS       GPIO_NUM_6
#define PIN_MB_TX       GPIO_NUM_42
#define PIN_MB_RX       GPIO_NUM_47

// Expansion SPI (mikroBUS + header), SPI3
#define PIN_EXP_SCK     GPIO_NUM_7
#define PIN_EXP_MOSI    GPIO_NUM_8
#define PIN_EXP_MISO    GPIO_NUM_9
#define PIN_EXP_CS2     GPIO_NUM_10
#define PIN_EXP_IO      GPIO_NUM_26

// On-board SPI (LoRa, Ethernet, microSD), SPI2 native pins
#define ONBOARD_SPI_HOST SPI2_HOST
#define PIN_SPI_MOSI    GPIO_NUM_11
#define PIN_SPI_SCK     GPIO_NUM_12
#define PIN_SPI_MISO    GPIO_NUM_13
#define PIN_ETH_CS      GPIO_NUM_14
#define PIN_ETH_INT     GPIO_NUM_15   // W5500 reset is tied to system reset
#define PIN_SD_CS       GPIO_NUM_16
#define PIN_LORA_NSS    GPIO_NUM_33
#define PIN_LORA_BUSY   GPIO_NUM_34
#define PIN_LORA_DIO1   GPIO_NUM_35
#define PIN_LORA_NRST   GPIO_NUM_36

// I2C (mikroBUS, Qwiic, header)
#define PIN_I2C_SDA     GPIO_NUM_17
#define PIN_I2C_SCL     GPIO_NUM_18

// USB Serial/JTAG is fixed on GPIO19/20.

// WS2812B-2020 status LED, through a 5 V buffer
#define PIN_LED_DIN     GPIO_NUM_21

// CAN (TWAI), SN65HVD230
#define PIN_CAN_TX      GPIO_NUM_37
#define PIN_CAN_RX      GPIO_NUM_38
#define CAN_DEFAULT_BITRATE 250000   // Robust IO tools' default

// RS-485/422, ADM2587E. DE is pulled low; receiver always enabled.
#define PIN_RS485_TX    GPIO_NUM_39
#define PIN_RS485_RX    GPIO_NUM_40
#define PIN_RS485_DE    GPIO_NUM_41
#define RS485_UART      UART_NUM_1

// RS-232, MAX3232E, on the UART0 pins (boot ROM prints here at reset)
#define PIN_RS232_TX    GPIO_NUM_43
#define PIN_RS232_RX    GPIO_NUM_44
#define RS232_UART      UART_NUM_0

// mikroBUS UART is UART2 (not started yet).

// Spares: GPIO3, 45, 46 (strapping, test pads), GPIO48 (header pin 12)
