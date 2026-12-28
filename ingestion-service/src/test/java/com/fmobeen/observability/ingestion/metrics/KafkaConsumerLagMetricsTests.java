package com.fmobeen.observability.ingestion.metrics;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;
import org.apache.kafka.common.TopicPartition;
import org.junit.jupiter.api.Test;

class KafkaConsumerLagMetricsTests {

    @Test
    void sumsLagForUncommittedAndBehindPartitionsWithoutNegativeValues() {
        TopicPartition consumed = new TopicPartition("log-events", 0);
        TopicPartition uncommitted = new TopicPartition("log-events", 1);
        TopicPartition ahead = new TopicPartition("log-events", 2);

        long lag = KafkaConsumerLagMetrics.calculateLag(
                Map.of(consumed, 10L, ahead, 20L),
                Map.of(consumed, 15L, uncommitted, 7L, ahead, 15L));

        assertThat(lag).isEqualTo(12L);
    }
}
