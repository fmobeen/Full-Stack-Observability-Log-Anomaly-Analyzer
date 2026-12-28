package com.fmobeen.observability.ingestion.metrics;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicLong;
import java.util.stream.Collectors;
import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.ListOffsetsResult;
import org.apache.kafka.clients.admin.OffsetSpec;
import org.apache.kafka.clients.admin.TopicDescription;
import org.apache.kafka.clients.consumer.OffsetAndMetadata;
import org.apache.kafka.common.KafkaException;
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.common.TopicPartitionInfo;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class KafkaConsumerLagMetrics {

    private static final Logger logger = LoggerFactory.getLogger(KafkaConsumerLagMetrics.class);
    private static final long ADMIN_TIMEOUT_SECONDS = 5;

    private final AdminClient adminClient;
    private final String topic;
    private final String consumerGroup;
    private final AtomicLong lagRecords = new AtomicLong();
    private final Counter collectionErrors;

    public KafkaConsumerLagMetrics(
            AdminClient adminClient,
            MeterRegistry registry,
            @Value("${app.kafka.topic}") String topic,
            @Value("${spring.kafka.consumer.group-id}") String consumerGroup) {
        this.adminClient = adminClient;
        this.topic = topic;
        this.consumerGroup = consumerGroup;
        Gauge.builder("app.kafka.consumer.lag.records", lagRecords, AtomicLong::get)
                .description("Unconsumed records across all partitions for the ingestion consumer group")
                .tag("topic", topic)
                .tag("consumer_group", consumerGroup)
                .register(registry);
        collectionErrors = Counter.builder("app.kafka.consumer.lag.collection.errors")
                .description("Failures while collecting Kafka consumer lag")
                .register(registry);
    }

    @Scheduled(
            fixedDelayString = "${app.metrics.kafka-lag-interval-ms:15000}",
            initialDelayString = "${app.metrics.kafka-lag-initial-delay-ms:10000}")
    public void refreshLag() {
        try {
            Map<String, TopicDescription> descriptions = adminClient.describeTopics(List.of(topic))
                    .allTopicNames()
                    .get(ADMIN_TIMEOUT_SECONDS, TimeUnit.SECONDS);
            List<TopicPartition> partitions = descriptions.get(topic).partitions().stream()
                    .map(TopicPartitionInfo::partition)
                    .map(partition -> new TopicPartition(topic, partition))
                    .toList();
            Map<TopicPartition, OffsetSpec> offsetRequests = new HashMap<>();
            partitions.forEach(partition -> offsetRequests.put(partition, OffsetSpec.latest()));

            Map<TopicPartition, OffsetAndMetadata> committed = adminClient
                    .listConsumerGroupOffsets(consumerGroup)
                    .partitionsToOffsetAndMetadata()
                    .get(ADMIN_TIMEOUT_SECONDS, TimeUnit.SECONDS);
            Map<TopicPartition, ListOffsetsResult.ListOffsetsResultInfo> endOffsets = adminClient
                    .listOffsets(offsetRequests)
                    .all()
                    .get(ADMIN_TIMEOUT_SECONDS, TimeUnit.SECONDS);

            Map<TopicPartition, Long> committedOffsets = committed.entrySet().stream()
                    .filter(entry -> topic.equals(entry.getKey().topic()))
                    .collect(Collectors.toMap(Map.Entry::getKey, entry -> entry.getValue().offset()));
            Map<TopicPartition, Long> latestOffsets = endOffsets.entrySet().stream()
                    .collect(Collectors.toMap(Map.Entry::getKey, entry -> entry.getValue().offset()));
            lagRecords.set(calculateLag(committedOffsets, latestOffsets));
        } catch (InterruptedException exception) {
            Thread.currentThread().interrupt();
            recordCollectionFailure(exception);
        } catch (ExecutionException | TimeoutException | KafkaException exception) {
            recordCollectionFailure(exception);
        }
    }

    static long calculateLag(
            Map<TopicPartition, Long> committedOffsets,
            Map<TopicPartition, Long> latestOffsets) {
        return latestOffsets.entrySet().stream()
                .mapToLong(entry -> Math.max(
                        0L,
                        entry.getValue() - committedOffsets.getOrDefault(entry.getKey(), 0L)))
                .sum();
    }

    private void recordCollectionFailure(Exception exception) {
        collectionErrors.increment();
        logger.warn("Could not refresh Kafka consumer lag for group {}", consumerGroup, exception);
    }
}
