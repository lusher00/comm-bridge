// One WS2812B-2020 on PIN_LED_DIN (through a 5 V buffer).
#include "board.h"
#include "ports.h"
#include "led_strip.h"

static led_strip_handle_t s_led;

esp_err_t status_led_init(void)
{
    led_strip_config_t strip = {
        .strip_gpio_num = PIN_LED_DIN, .max_leds = 1, .led_model = LED_MODEL_WS2812,
        .color_component_format = LED_STRIP_COLOR_COMPONENT_FMT_GRB,
    };
    led_strip_rmt_config_t rmt = { .resolution_hz = 10 * 1000 * 1000 };
    esp_err_t err = led_strip_new_rmt_device(&strip, &rmt, &s_led);
    if (err == ESP_OK) err = led_strip_clear(s_led);
    return err;
}

void status_led_set(uint8_t r, uint8_t g, uint8_t b)
{
    if (!s_led) return;
    led_strip_set_pixel(s_led, 0, r, g, b);
    led_strip_refresh(s_led);
}
