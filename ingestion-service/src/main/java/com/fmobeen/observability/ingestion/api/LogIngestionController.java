package com.fmobeen.observability.ingestion.api;

import com.fmobeen.observability.ingestion.events.LogEvent;
import com.fmobeen.observability.ingestion.metrics.IngestionMetrics;
import com.fmobeen.observability.ingestion.persistence.EventIngestionService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Size;
import java.util.List;
import java.util.Map;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/internal/log-events")
public class LogIngestionController {

    private final EventIngestionService ingestionService;
    private final IngestionMetrics metrics;

    public LogIngestionController(EventIngestionService ingestionService, IngestionMetrics metrics) {
        this.ingestionService = ingestionService;
        this.metrics = metrics;
    }

    @PostMapping
    public Map<String, Integer> ingest(@RequestBody @Valid @Size(min = 1, max = 50_000) List<@Valid LogEvent> events) {
        int inserted = ingestionService.publishAndAwait(events);
        metrics.eventsIngested(inserted);
        return Map.of("inserted", inserted);
    }
}
