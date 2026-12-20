/* TwinLab exhibition rig — ESP32 + MPU6050 + SHT31 + LM393 on a 775 motor.
 *
 * Sensor code is the bench-tested 08_mpu_sht_motor firmware, unchanged. The
 * WiFi-station + SNTP + publish-only MQTT path is copied from twinlab_node_v1
 * (see that file for the reasoning behind the hand-rolled client).
 *
 * Publishes on the locked contract (CLAUDE.md §4), once per ~1.3 s window:
 *     twinlab/device/<TL-xxxxxx>/sensor/{vibration,rpm,temperature,humidity}
 * vibration = RMS of the AC accel magnitude over a 1 s, 500 Hz window, in g.
 * The motor runs from the PWM knob; no signal goes from the ESP32 to the motor.
 */
#include <assert.h>
#include <errno.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include <sys/time.h>
#include <time.h>

#include "driver/gpio.h"
#include "driver/i2c_master.h"
#include "esp_attr.h"
#include "esp_event.h"
#include "esp_log.h"
#include "esp_mac.h"
#include "esp_netif.h"
#include "esp_netif_sntp.h"
#include "esp_rom_sys.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/event_groups.h"
#include "freertos/task.h"
#include "lwip/netdb.h"
#include "lwip/sockets.h"
#include "nvs_flash.h"

#include "secrets.h"

/* 0 = USB mode: no WiFi/MQTT; the serial line below is the data feed and
   serial_bridge.py on the laptop publishes it. 1 = WiFi + MQTT from the board. */
#ifndef RIG_WIFI
#define RIG_WIFI 0
#endif

#include "vibfeat.h"

#define PIN_SDA   21
#define PIN_SCL   22
#define MPU_ADDR  0x68     // AD0 low or open
#define SHT_ADDR  0x44     // 0x45 if the scan says so
#define PIN_TACH  34

#define TACH_SLOTS 4       // holes in the disc: 4 (drilled 2026-12-21); 1 for a single flag
#define MAX_RPM    20000   // edges faster than this are treated as noise
#define MIN_GAP_US (60000000LL / ((int64_t)MAX_RPM * TACH_SLOTS))

#define SAMPLES      512
#define SAMPLE_US    2000      // 500 Hz, about 1 s per window
#define LSB_PER_G    8192.0f   // +/-4 g

#define DEVICE_ID_MAXLEN 9     // "TL-" + 6 hex chars

static const char *TAG = "twinlab-rig";
static char g_device_id[DEVICE_ID_MAXLEN + 1];
static int mqtt_sock = -1;

static void delay_ms(int ms) { vTaskDelay(pdMS_TO_TICKS(ms)); }

static i2c_master_bus_handle_t bus;
static i2c_master_dev_handle_t mpu, sht;

static i2c_master_dev_handle_t add_dev(uint8_t addr, uint32_t hz) {
    i2c_device_config_t d = { .dev_addr_length = I2C_ADDR_BIT_LEN_7, .device_address = addr, .scl_speed_hz = hz };
    i2c_master_dev_handle_t h;
    ESP_ERROR_CHECK(i2c_master_bus_add_device(bus, &d, &h));
    return h;
}

// ---- MPU6050 ----
static esp_err_t mpu_write(uint8_t reg, uint8_t val) {
    uint8_t w[2] = { reg, val };
    return i2c_master_transmit(mpu, w, 2, 100);
}

static esp_err_t mpu_init(void) {
    esp_err_t e = mpu_write(0x6B, 0x01);        // wake, gyro clock
    if (e == ESP_OK) e = mpu_write(0x1A, 0x01); // low-pass: accel 184 Hz
    if (e == ESP_OK) e = mpu_write(0x1C, 0x08); // +/-4 g
    delay_ms(50);
    return e;
}

// One window: vibration RMS and peak in g (gravity removed), mean_g = size of the steady part.
static int16_t g_win[SAMPLES][3];   // file scope: vibfeat_compute() reads the same window after the tach is read
static esp_err_t mpu_window(float *rms, float *peak, float *mean_g) {
    float mean[3] = {0};
    int64_t next = esp_timer_get_time();
    for (int i = 0; i < SAMPLES; i++) {
        uint8_t reg = 0x3B, b[6];
        esp_err_t e = i2c_master_transmit_receive(mpu, &reg, 1, b, 6, 20);
        if (e != ESP_OK) return e;
        for (int a = 0; a < 3; a++) {
            g_win[i][a] = (int16_t)((b[2 * a] << 8) | b[2 * a + 1]);
            mean[a] += g_win[i][a];
        }
        next += SAMPLE_US;
        int64_t wait = next - esp_timer_get_time();
        if (wait > 0) esp_rom_delay_us((uint32_t)wait);
    }
    for (int a = 0; a < 3; a++) mean[a] /= SAMPLES;

    float sum = 0, max = 0;
    for (int i = 0; i < SAMPLES; i++) {
        float sq = 0;
        for (int a = 0; a < 3; a++) { float d = g_win[i][a] - mean[a]; sq += d * d; }
        sum += sq;
        if (sq > max) max = sq;
    }
    *rms = sqrtf(sum / SAMPLES) / LSB_PER_G;
    *peak = sqrtf(max) / LSB_PER_G;
    *mean_g = sqrtf(mean[0] * mean[0] + mean[1] * mean[1] + mean[2] * mean[2]) / LSB_PER_G;
    return ESP_OK;
}

// ---- SHT31 ----
static uint8_t crc8(const uint8_t *d, int n) {  // poly 0x31, init 0xFF (datasheet)
    uint8_t c = 0xFF;
    while (n--) {
        c ^= *d++;
        for (int i = 0; i < 8; i++) c = (c & 0x80) ? (uint8_t)((c << 1) ^ 0x31) : (uint8_t)(c << 1);
    }
    return c;
}

static esp_err_t sht_read(float *t, float *rh) {
    uint8_t cmd[2] = { 0x24, 0x00 }, r[6];
    esp_err_t e = i2c_master_transmit(sht, cmd, 2, 100);
    if (e != ESP_OK) return e;
    delay_ms(30);
    e = i2c_master_receive(sht, r, 6, 100);
    if (e != ESP_OK) return e;
    if (crc8(r, 2) != r[2] || crc8(r + 3, 2) != r[5]) return ESP_ERR_INVALID_CRC;
    *t = -45.0f + 175.0f * ((r[0] << 8) | r[1]) / 65535.0f;
    *rh = 100.0f * ((r[3] << 8) | r[4]) / 65535.0f;
    return ESP_OK;
}

// ---- LM393 tach ----
static portMUX_TYPE mux = portMUX_INITIALIZER_UNLOCKED;
static uint32_t pulses;
static int64_t last_edge_us;
static uint32_t g_tach_pulses;   // edges counted in the last window (diagnostic)

static void IRAM_ATTR on_pulse(void *arg) {
    int64_t now = esp_timer_get_time();
    portENTER_CRITICAL_ISR(&mux);
    if (now - last_edge_us >= MIN_GAP_US) { pulses++; last_edge_us = now; }
    portEXIT_CRITICAL_ISR(&mux);
}

static void tach_init(void) {
    gpio_config_t io = { .pin_bit_mask = 1ULL << PIN_TACH, .mode = GPIO_MODE_INPUT, .intr_type = GPIO_INTR_NEGEDGE };
    ESP_ERROR_CHECK(gpio_config(&io));
    ESP_ERROR_CHECK(gpio_install_isr_service(0));
    ESP_ERROR_CHECK(gpio_isr_handler_add(PIN_TACH, on_pulse, NULL));
}

// RPM since the previous call: timed edge to edge while turning, by window length on the first one.
static float tach_rpm(void) {
    static int64_t prev_edge, prev_time;
    static bool was_turning;
    portENTER_CRITICAL(&mux);
    uint32_t p = pulses;
    int64_t edge = last_edge_us;
    pulses = 0;
    portEXIT_CRITICAL(&mux);

    int64_t now = esp_timer_get_time();
    int64_t span = was_turning ? edge - prev_edge : now - prev_time;
    g_tach_pulses = p;
    was_turning = p > 0;
    prev_edge = edge;
    prev_time = now;
    return (p && span > 0) ? p * 60000000.0f / ((float)span * TACH_SLOTS) : 0;
}

// ---- wifi station + SNTP (from twinlab_node_v1) ----
#define WIFI_CONNECTED_BIT BIT0
static EventGroupHandle_t net_evt;

static void wifi_evt(void *arg, esp_event_base_t base, int32_t id, void *data) {
    if (base == WIFI_EVENT && id == WIFI_EVENT_STA_START) {
        esp_wifi_connect();
    } else if (base == WIFI_EVENT && id == WIFI_EVENT_STA_DISCONNECTED) {
        xEventGroupClearBits(net_evt, WIFI_CONNECTED_BIT);
        ESP_LOGW(TAG, "wifi disconnected, retrying");
        esp_wifi_connect();
    } else if (base == IP_EVENT && id == IP_EVENT_STA_GOT_IP) {
        ip_event_got_ip_t *e = data;
        ESP_LOGI(TAG, "got IP " IPSTR, IP2STR(&e->ip_info.ip));
        xEventGroupSetBits(net_evt, WIFI_CONNECTED_BIT);
    }
}

static void wifi_start(void) {
    net_evt = xEventGroupCreate();
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    esp_netif_create_default_wifi_sta();
    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));
    ESP_ERROR_CHECK(esp_event_handler_instance_register(WIFI_EVENT, ESP_EVENT_ANY_ID, wifi_evt, NULL, NULL));
    ESP_ERROR_CHECK(esp_event_handler_instance_register(IP_EVENT, IP_EVENT_STA_GOT_IP, wifi_evt, NULL, NULL));
    wifi_config_t wc = { .sta = { .ssid = WIFI_SSID, .password = WIFI_PASSWORD } };
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_STA, &wc));
    ESP_ERROR_CHECK(esp_wifi_start());
    ESP_LOGI(TAG, "joining wifi \"%s\"", WIFI_SSID);
    xEventGroupWaitBits(net_evt, WIFI_CONNECTED_BIT, pdFALSE, pdTRUE, portMAX_DELAY);
}

static void sntp_sync(void) {
    esp_sntp_config_t cfg = ESP_NETIF_SNTP_DEFAULT_CONFIG("pool.ntp.org");
    ESP_ERROR_CHECK(esp_netif_sntp_init(&cfg));
    if (esp_netif_sntp_sync_wait(pdMS_TO_TICKS(15000)) != ESP_OK)
        ESP_LOGW(TAG, "NTP sync timed out — ts values will be wrong until it catches up");
}

// ---- mqtt: publish-only 3.1.1 over raw TCP (from twinlab_node_v1) ----
static int mqtt_encode_len(uint8_t *out, size_t len) {
    int i = 0;
    do {
        uint8_t b = len & 0x7F;
        len >>= 7;
        if (len) b |= 0x80;
        out[i++] = b;
    } while (len && i < 4);
    return i;
}

static void mqtt_close(void) { if (mqtt_sock >= 0) { close(mqtt_sock); mqtt_sock = -1; } }

static bool mqtt_connect_broker(void) {
    struct addrinfo hints = { .ai_family = AF_INET, .ai_socktype = SOCK_STREAM };
    struct addrinfo *res = NULL;
    char port[8];
    snprintf(port, sizeof port, "%d", MQTT_PORT);
    if (getaddrinfo(MQTT_HOST, port, &hints, &res) != 0 || !res) {
        ESP_LOGW(TAG, "mqtt: cannot resolve %s", MQTT_HOST);
        return false;
    }
    int s = socket(res->ai_family, res->ai_socktype, 0);
    if (s < 0) { freeaddrinfo(res); return false; }
    struct timeval to = { .tv_sec = 5 };
    setsockopt(s, SOL_SOCKET, SO_SNDTIMEO, &to, sizeof to);
    setsockopt(s, SOL_SOCKET, SO_RCVTIMEO, &to, sizeof to);
    bool tcp_ok = connect(s, res->ai_addr, res->ai_addrlen) == 0;
    freeaddrinfo(res);
    if (!tcp_ok) {
        ESP_LOGW(TAG, "mqtt: TCP connect to %s:%d failed (errno %d)", MQTT_HOST, MQTT_PORT, errno);
        close(s);
        return false;
    }
    const char *cid = g_device_id;
    uint16_t cid_len = strlen(cid);
    uint8_t vh[] = { 0, 4, 'M', 'Q', 'T', 'T', 4, 0x02, 0, 0 };   // clean session, keepalive off
    size_t rem = sizeof vh + 2 + cid_len;
    uint8_t pkt[64];
    int p = 0;
    pkt[p++] = 0x10;
    p += mqtt_encode_len(pkt + p, rem);
    memcpy(pkt + p, vh, sizeof vh); p += sizeof vh;
    pkt[p++] = cid_len >> 8; pkt[p++] = cid_len & 0xFF;
    memcpy(pkt + p, cid, cid_len); p += cid_len;
    if (send(s, pkt, p, 0) != p) { close(s); return false; }
    uint8_t ack[4];
    if (recv(s, ack, 4, 0) != 4 || ack[0] != 0x20 || ack[3] != 0x00) {
        ESP_LOGW(TAG, "mqtt: no/!CONNACK from broker");
        close(s);
        return false;
    }
    mqtt_sock = s;
    ESP_LOGI(TAG, "mqtt connected to %s:%d", MQTT_HOST, MQTT_PORT);
    return true;
}

// ponytail: reconnect is inline in the sensor loop; a dead broker stalls one window by up to 5 s.
static void mqtt_ensure(void) {
    static int64_t next_try_ms = 0;
    if (mqtt_sock >= 0) return;
    int64_t now = esp_timer_get_time() / 1000;
    if (now < next_try_ms) return;
    if (!mqtt_connect_broker()) next_try_ms = now + 3000;
}

static void mqtt_publish(const char *topic, const char *payload) {
    if (mqtt_sock < 0) return;
    uint16_t tlen = strlen(topic), plen = strlen(payload);
    uint8_t pkt[192];
    int p = 0;
    pkt[p++] = 0x30;                            // PUBLISH, QoS 0
    p += mqtt_encode_len(pkt + p, 2 + tlen + plen);
    pkt[p++] = tlen >> 8; pkt[p++] = tlen & 0xFF;
    memcpy(pkt + p, topic, tlen);   p += tlen;
    memcpy(pkt + p, payload, plen); p += plen;
    if (send(mqtt_sock, pkt, p, 0) != p) {
        ESP_LOGW(TAG, "mqtt: publish failed (errno %d) — dropping socket", errno);
        mqtt_close();
    }
}

static long long epoch_ms(void) {
    struct timeval tv;
    gettimeofday(&tv, NULL);
    return (long long)tv.tv_sec * 1000 + tv.tv_usec / 1000;
}

static void pub_reading(const char *sensor, float value, const char *unit) {
    char topic[96], payload[128];
    snprintf(topic, sizeof topic, "twinlab/device/%s/sensor/%s", g_device_id, sensor);
    long long ts = epoch_ms();
    if (ts < 1700000000000LL)   // clock not NTP-synced yet (still 1970): let ingestion stamp it (ingestion.py falls back to server time)
        snprintf(payload, sizeof payload, "{\"value\":%.5f,\"unit\":\"%s\"}", value, unit);
    else
        snprintf(payload, sizeof payload, "{\"value\":%.5f,\"unit\":\"%s\",\"ts\":%lld}", value, unit, ts);
    mqtt_publish(topic, payload);
}

// Feature sensors can be NaN (no rpm yet, harmonic above Nyquist): publish only real numbers.
static void pub_feature(const char *sensor, float value, const char *unit) {
    if (isfinite(value)) pub_reading(sensor, value, unit);
}

void app_main(void) {
    assert(crc8((const uint8_t[]){ 0xBE, 0xEF }, 2) == 0x92);   // SHT31 datasheet self-check
    uint8_t lb[4];
    assert(mqtt_encode_len(lb, 128) == 2 && lb[0] == 0x80 && lb[1] == 0x01);

    if (nvs_flash_init() != ESP_OK) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        ESP_ERROR_CHECK(nvs_flash_init());
    }
    uint8_t mac[6];
    ESP_ERROR_CHECK(esp_efuse_mac_get_default(mac));
    snprintf(g_device_id, sizeof g_device_id, "TL-%02X%02X%02X", mac[3], mac[4], mac[5]);
    ESP_LOGI(TAG, "device id: %s", g_device_id);

    i2c_master_bus_config_t cfg = {
        .i2c_port = I2C_NUM_0, .sda_io_num = PIN_SDA, .scl_io_num = PIN_SCL,
        .clk_source = I2C_CLK_SRC_DEFAULT, .glitch_ignore_cnt = 7,
        .flags.enable_internal_pullup = true,
    };
    ESP_ERROR_CHECK(i2c_new_master_bus(&cfg, &bus));
    mpu = add_dev(MPU_ADDR, 400000);
    sht = add_dev(SHT_ADDR, 100000);
    tach_init();
    esp_err_t e = mpu_init();
    if (e != ESP_OK) printf("MPU6050 init failed: %s\n", esp_err_to_name(e));

#if RIG_WIFI
    wifi_start();
    sntp_sync();
#endif

    for (;;) {
#if RIG_WIFI
        mqtt_ensure();
#endif
        float rms, peak, mean_g, t, rh;
        e = mpu_window(&rms, &peak, &mean_g);
        float rpm = tach_rpm();
        printf("[%s] RPM %.0f | ", g_device_id, rpm);
        pub_reading("rpm", rpm, "rpm");
        if (e != ESP_OK || mean_g < 0.5f) {     // no gravity = chip reset to sleep, or bad data
            printf("Vib: MPU6050 not reading (check 0x68 wiring)");
            i2c_master_bus_reset(bus);
            mpu_init();
        } else {
            vibfeat_t vf;
            vibfeat_compute(g_win, SAMPLES, LSB_PER_G, 1000000.0f / SAMPLE_US, rpm, &vf);
            float fd_share = 0, fdom = vibfeat_fdom(SAMPLES, 1000000.0f / SAMPLE_US, 5.0f, &fd_share);
            printf("Tach p=%u | Fdom %.1f Hz = %.0f rpm (%.0f%%) | ", (unsigned)g_tach_pulses, fdom, fdom * 60.0f, fd_share * 100.0f);
            printf("Vib RMS %.3f g | Peak %.3f g | Crest %.2f | Kurt %.2f | 1x %.4f | 2x %.4f | 3x %.4f | Res %.3f",
                   rms, peak, vf.crest, vf.kurtosis, vf.a1x, vf.a2x, vf.a3x, vf.resid_frac);
            pub_reading("vibration", rms, "g");
            pub_feature("vib_peak", vf.peak, "g");
            pub_feature("vib_crest", vf.crest, "");
            pub_feature("vib_kurtosis", vf.kurtosis, "");
            pub_feature("vib_1x", vf.a1x, "g");
            pub_feature("vib_2x", vf.a2x, "g");
            pub_feature("vib_3x", vf.a3x, "g");
            pub_feature("vib_resid", vf.resid_frac, "");
        }

        e = sht_read(&t, &rh);
        if (e == ESP_OK) {
            printf(" | Temp %.2f C | RH %.1f %%\n", t, rh);
            pub_reading("temperature", t, "C");
            pub_reading("humidity", rh, "%");
        } else {
            printf(" | SHT31: %s\n", esp_err_to_name(e));
            i2c_master_bus_reset(bus);
        }
        delay_ms(200);
    }
}
