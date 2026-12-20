// Ethernet: W5500 on the on-board SPI bus, DHCP client.
#include <string.h>
#include "board.h"
#include "ports.h"
#include "esp_eth.h"
#include "esp_eth_mac_w5500.h"
#include "esp_eth_phy_w5500.h"
#include "esp_netif.h"
#include "esp_event.h"
#include "esp_mac.h"
#include "esp_log.h"

static const char *TAG = "eth";
static esp_eth_handle_t s_eth;
static esp_netif_t *s_netif;
static bool s_link;

static void on_eth_event(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    if (id == ETHERNET_EVENT_CONNECTED)    { s_link = true;  ESP_LOGI(TAG, "link up"); }
    if (id == ETHERNET_EVENT_DISCONNECTED) { s_link = false; ESP_LOGI(TAG, "link down"); }
}

static void on_got_ip(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    const ip_event_got_ip_t *e = data;
    ESP_LOGI(TAG, "ip " IPSTR, IP2STR(&e->ip_info.ip));
}

esp_err_t eth_init(void)
{
    spi_device_interface_config_t dev = {
        .mode = 0, .clock_speed_hz = 20 * 1000 * 1000, .spics_io_num = PIN_ETH_CS, .queue_size = 20,
    };
    eth_w5500_config_t w5500 = ETH_W5500_DEFAULT_CONFIG(ONBOARD_SPI_HOST, &dev);
    w5500.base.int_gpio_num = PIN_ETH_INT;

    eth_mac_config_t mac_cfg = ETH_MAC_DEFAULT_CONFIG();
    eth_phy_config_t phy_cfg = ETH_PHY_DEFAULT_CONFIG();
    phy_cfg.reset_gpio_num = -1;            // W5500 reset is tied to system reset
    esp_eth_mac_t *mac = esp_eth_mac_new_w5500(&w5500, &mac_cfg);
    esp_eth_phy_t *phy = esp_eth_phy_new_w5500(&phy_cfg);
    if (!mac || !phy) return ESP_FAIL;

    esp_eth_config_t cfg = ETH_DEFAULT_CONFIG(mac, phy);
    esp_err_t err = esp_eth_driver_install(&cfg, &s_eth);   // reads VERSIONR, fails if no W5500
    if (err != ESP_OK) { mac->del(mac); phy->del(phy); return err; }

    // The W5500 has no MAC address of its own: use the chip's Ethernet MAC from eFuse.
    uint8_t addr[6];
    esp_read_mac(addr, ESP_MAC_ETH);
    esp_eth_ioctl(s_eth, ETH_CMD_S_MAC_ADDR, addr);

    esp_netif_config_t ncfg = ESP_NETIF_DEFAULT_ETH();
    s_netif = esp_netif_new(&ncfg);
    esp_netif_attach(s_netif, esp_eth_new_netif_glue(s_eth));
    esp_event_handler_register(ETH_EVENT, ESP_EVENT_ANY_ID, on_eth_event, NULL);
    esp_event_handler_register(IP_EVENT, IP_EVENT_ETH_GOT_IP, on_got_ip, NULL);
    return esp_eth_start(s_eth);
}

cJSON *eth_status(void)
{
    cJSON *o = cJSON_CreateObject();
    cJSON_AddBoolToObject(o, "present", s_eth != NULL);
    cJSON_AddBoolToObject(o, "link", s_link);
    esp_netif_ip_info_t ip = {0};
    char buf[16] = "";
    if (s_netif && esp_netif_get_ip_info(s_netif, &ip) == ESP_OK) esp_ip4addr_ntoa(&ip.ip, buf, sizeof buf);
    cJSON_AddStringToObject(o, "ip", buf);
    return o;
}
