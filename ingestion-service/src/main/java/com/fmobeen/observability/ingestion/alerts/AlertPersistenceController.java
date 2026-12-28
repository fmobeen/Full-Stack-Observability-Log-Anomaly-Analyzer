package com.fmobeen.observability.ingestion.alerts;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Size;
import java.util.List;
import java.util.Map;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/internal/alerts")
public class AlertPersistenceController {

    private final AlertPersistenceService persistenceService;

    public AlertPersistenceController(AlertPersistenceService persistenceService) {
        this.persistenceService = persistenceService;
    }

    @PostMapping
    public Map<String, Integer> persist(
            @RequestBody @Valid @Size(min = 1, max = 50_000) List<@Valid AlertObservation> observations) {
        return Map.of("persisted", persistenceService.persist(observations));
    }
}
