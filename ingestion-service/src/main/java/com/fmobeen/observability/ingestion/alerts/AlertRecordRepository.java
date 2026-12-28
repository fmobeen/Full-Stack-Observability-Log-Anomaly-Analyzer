package com.fmobeen.observability.ingestion.alerts;

import org.springframework.data.jpa.repository.JpaRepository;

public interface AlertRecordRepository extends JpaRepository<AlertRecord, String> {
}
