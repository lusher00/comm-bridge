// On-board SPI bus (SPI2): SX1262, W5500 and microSD share it. Each driver
// adds its own device; this file only brings the bus up.
#include "board.h"
#include "ports.h"
#include "driver/spi_master.h"

esp_err_t onboard_spi_init(void)
{
    // Every chip select high before the bus starts, so no device sees a stray clock.
    const gpio_num_t cs[] = { PIN_LORA_NSS, PIN_ETH_CS, PIN_SD_CS };
    for (int i = 0; i < 3; i++) {
        gpio_set_level(cs[i], 1);
        gpio_set_direction(cs[i], GPIO_MODE_OUTPUT);
    }
    spi_bus_config_t bus = {
        .mosi_io_num = PIN_SPI_MOSI, .miso_io_num = PIN_SPI_MISO, .sclk_io_num = PIN_SPI_SCK,
        .quadwp_io_num = -1, .quadhd_io_num = -1,
        .max_transfer_sz = 4096,            // sdspi needs at least 4000
    };
    return spi_bus_initialize(ONBOARD_SPI_HOST, &bus, SPI_DMA_CH_AUTO);
}
