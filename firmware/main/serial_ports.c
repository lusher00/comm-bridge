// RS-485/422 (UART1, ADM2587E) and RS-232 (UART0, MAX3232E).
// Raw byte access only for now; passthrough and Modbus RTU come later.
#include "board.h"
#include "ports.h"
#include "driver/uart.h"
#include "freertos/FreeRTOS.h"

static esp_err_t port_init(uart_port_t port, uint32_t baud, int tx, int rx, int rts)
{
    uart_config_t cfg = {
        .baud_rate = baud, .data_bits = UART_DATA_8_BITS, .parity = UART_PARITY_DISABLE,
        .stop_bits = UART_STOP_BITS_1, .flow_ctrl = UART_HW_FLOWCTRL_DISABLE,
    };
    esp_err_t err = uart_driver_install(port, 1024, 1024, 0, NULL, 0);
    if (err == ESP_OK) err = uart_param_config(port, &cfg);
    if (err == ESP_OK) err = uart_set_pin(port, tx, rx, rts, UART_PIN_NO_CHANGE);
    return err;
}

esp_err_t rs485_init(uint32_t baud)
{
    esp_err_t err = port_init(RS485_UART, baud, PIN_RS485_TX, PIN_RS485_RX, PIN_RS485_DE);
    // Half duplex: the driver raises DE (on RTS) around each transmission.
    // The board ships bridged for 2-wire. For RS-422 / 4-wire with a single
    // driver on the pair, DE can instead be held high.
    if (err == ESP_OK) err = uart_set_mode(RS485_UART, UART_MODE_RS485_HALF_DUPLEX);
    return err;
}

int rs485_write(const uint8_t *d, size_t n) { return uart_write_bytes(RS485_UART, d, n); }
int rs485_read(uint8_t *d, size_t max, uint32_t ms) { return uart_read_bytes(RS485_UART, d, max, pdMS_TO_TICKS(ms)); }

esp_err_t rs232_init(uint32_t baud)
{
    return port_init(RS232_UART, baud, PIN_RS232_TX, PIN_RS232_RX, UART_PIN_NO_CHANGE);
}

int rs232_write(const uint8_t *d, size_t n) { return uart_write_bytes(RS232_UART, d, n); }
int rs232_read(uint8_t *d, size_t max, uint32_t ms) { return uart_read_bytes(RS232_UART, d, max, pdMS_TO_TICKS(ms)); }
