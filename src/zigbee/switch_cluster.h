#ifndef _SWITCH_CLUSTER_H_
#define _SWITCH_CLUSTER_H_

#include "base_components/button.h"
#include "base_components/led.h"
#include "hal/zigbee.h"
#include <stdint.h>

typedef struct {
    uint8_t  mode;
    uint8_t  action;
    uint8_t  relay_mode;
    uint8_t  relay_index;
    uint16_t button_long_press_duration;
    uint8_t  level_move_rate;
    uint8_t  binded_mode;
} zigbee_switch_cluster_config;

typedef struct {
    uint8_t              switch_idx;
    uint8_t              endpoint;
    uint8_t              mode;
    uint8_t              action;
    uint8_t              relay_mode;
    uint8_t              relay_index;
    uint8_t              binded_mode;
    button_t *           button;
    hal_zigbee_attribute attr_infos[10];
    uint16_t             follow_rx_count;
    uint8_t              follow_result;
    uint16_t             multistate_state;
    hal_zigbee_attribute multistate_attr_infos[4];
    uint8_t              level_move_rate;
    uint8_t              level_move_direction;
    led_t *              indicator_led;
} zigbee_switch_cluster;

void switch_cluster_add_to_endpoint(zigbee_switch_cluster *cluster,
                                    hal_zigbee_endpoint *endpoint);

void switch_cluster_callback_attr_write_trampoline(uint8_t endpoint,
                                                   uint16_t attribute_id);

void update_switch_clusters(void);

// Volatile diagnostics for inbound OnOff reports. No NV writes or radio sends.
typedef enum {
    FOLLOW_IDLE = 0,
    FOLLOW_RX = 1,
    FOLLOW_NO_TARGET = 2,
    FOLLOW_MULTIPLE_TARGETS = 3,
    FOLLOW_WRONG_EP = 4,
    FOLLOW_LOOKUP_FAILED = 5,
    FOLLOW_ADDR_MODE = 6,
    FOLLOW_WRONG_IEEE = 7,
    FOLLOW_BAD_HEADER = 8,
    FOLLOW_BAD_ATTR = 9,
    FOLLOW_ATTACHED = 10,
    FOLLOW_NO_LED = 11,
    FOLLOW_OTHER_MODE = 12,
    FOLLOW_ACCEPTED_OFF = 13,
    FOLLOW_ACCEPTED_ON = 14
} follow_diag_t;

void switch_cluster_note_report(uint8_t switch_ep, follow_diag_t result);

// Called only after the HAL has verified the sender against a local binding.
void switch_cluster_on_bound_report(uint8_t switch_ep, uint8_t on);

#endif
