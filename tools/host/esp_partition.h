#pragma once
#include <Arduino.h>
struct esp_partition_t {}; enum { ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_DATA_FAT, ESP_OK = 0 };
extern bool hostDiskUsed;                                           // true = something unreadable is on the disk already
inline const esp_partition_t* esp_partition_find_first(int, int, const char*) { static esp_partition_t p; return &p; }
inline int esp_partition_read(const esp_partition_t*, uint32_t, void* b, size_t n) { memset(b, hostDiskUsed ? 0x55 : 0xFF, n); return ESP_OK; }
