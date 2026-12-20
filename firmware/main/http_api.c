// HTTP API on every network interface (Ethernet now, Wi-Fi later), port 8090
// as canweb. Each route builds a JSON request for json_api_handle(), so HTTP
// and USB share one implementation.
//
//   GET  /api/bus             POST /api/send {"id":"123","data":"01 02","ext":false}
//   GET  /api/log?limit=500   POST /api/clear
//   GET  /api/info            POST /api {"cmd":...}   any JSON command
#include <stdlib.h>
#include <string.h>
#include "ports.h"
#include "esp_http_server.h"
#include "esp_log.h"

#define MAX_BODY 2048

static esp_err_t reply(httpd_req_t *req, char *json)
{
    if (!json) return httpd_resp_send_500(req);
    httpd_resp_set_type(req, "application/json");
    httpd_resp_set_hdr(req, "Cache-Control", "no-store");
    if (!strncmp(json, "{\"error\"", 8)) httpd_resp_set_status(req, "400 Bad Request");
    esp_err_t err = httpd_resp_sendstr(req, json);
    free(json);
    return err;
}

// Body as a JSON object with "cmd" forced to the route's command (NULL: keep the body's).
static esp_err_t handle_body(httpd_req_t *req, const char *cmd)
{
    if (req->content_len > MAX_BODY) return httpd_resp_send_err(req, HTTPD_400_BAD_REQUEST, "body too large");
    char *body = calloc(1, req->content_len + 1);
    if (!body) return httpd_resp_send_500(req);
    for (size_t got = 0; got < req->content_len;) {
        int r = httpd_req_recv(req, body + got, req->content_len - got);
        if (r <= 0) { free(body); return ESP_FAIL; }
        got += r;
    }
    cJSON *o = req->content_len ? cJSON_Parse(body) : cJSON_CreateObject();
    free(body);
    if (!cJSON_IsObject(o)) { cJSON_Delete(o); return reply(req, strdup("{\"error\":\"not a JSON object\"}")); }
    if (cmd) { cJSON_DeleteItemFromObject(o, "cmd"); cJSON_AddStringToObject(o, "cmd", cmd); }
    char *s = cJSON_PrintUnformatted(o);
    cJSON_Delete(o);
    char *out = json_api_handle(s);
    free(s);
    return reply(req, out);
}

static esp_err_t get_simple(httpd_req_t *req)
{
    char q[32], val[12], buf[64];
    const char *cmd = req->user_ctx;
    if (!strcmp(cmd, "log")) {
        int limit = 500;
        if (httpd_req_get_url_query_str(req, q, sizeof q) == ESP_OK &&
            httpd_query_key_value(q, "limit", val, sizeof val) == ESP_OK) limit = atoi(val);
        snprintf(buf, sizeof buf, "{\"cmd\":\"log\",\"limit\":%d}", limit);
    } else {
        snprintf(buf, sizeof buf, "{\"cmd\":\"%s\"}", cmd);
    }
    return reply(req, json_api_handle(buf));
}

static esp_err_t post_route(httpd_req_t *req) { return handle_body(req, req->user_ctx); }

esp_err_t http_api_init(void)
{
    httpd_config_t cfg = HTTPD_DEFAULT_CONFIG();
    cfg.server_port = 8090;
    cfg.stack_size = 8192;
    httpd_handle_t h;
    esp_err_t err = httpd_start(&h, &cfg);
    if (err != ESP_OK) return err;
    const httpd_uri_t routes[] = {
        { "/api/bus",   HTTP_GET,  get_simple, "bus" },
        { "/api/log",   HTTP_GET,  get_simple, "log" },
        { "/api/info",  HTTP_GET,  get_simple, "info" },
        { "/api/send",  HTTP_POST, post_route, "send" },
        { "/api/clear", HTTP_POST, post_route, "clear" },
        { "/api",       HTTP_POST, post_route, NULL },
    };
    for (size_t i = 0; i < sizeof routes / sizeof routes[0]; i++) httpd_register_uri_handler(h, &routes[i]);
    return ESP_OK;
}
