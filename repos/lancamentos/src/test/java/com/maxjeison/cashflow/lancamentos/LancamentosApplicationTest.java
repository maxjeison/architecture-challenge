// Copyright (C) 2026 MAX JEISON PRASS TECNOLOGIA LTDA (CNPJ 26.360.770/0001-39)
// All rights reserved.
// PROPRIETARY AND CONFIDENTIAL.
// No part of this software may be reproduced, distributed, or transmitted
// in any form or by any means without express written permission.

package com.maxjeison.cashflow.lancamentos;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

/**
 * Teste de contexto (boot completo) do microsserviço A.
 *
 * <p>Prova que o {@code ApplicationContext} sobe com o datasource real
 * (Testcontainers PostgreSQL), a migração Flyway aplica o schema {@code lancamentos}
 * e a auto-configuração Kafka ({@link KafkaTemplate}) participa do boot — AC-1/AC-2.
 *
 * <p>{@code @Testcontainers(disabledWithoutDocker = true)} pula a classe quando o
 * daemon Docker não está disponível (ex.: runner BYOI sem socket) — os testes
 * unitários continuam verdes e a subida real roda no host/CI com Docker.
 */
@Testcontainers(disabledWithoutDocker = true)
@SpringBootTest
class LancamentosApplicationTest {

    @Container
    static final PostgreSQLContainer<?> POSTGRES = new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasourceProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }

    @Autowired
    private ApplicationContext context;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @Autowired
    private KafkaTemplate<String, String> kafkaTemplate;

    @Test
    void contextoSobeEFlywayMigraSchemaLancamentos() {
        assertThat(context).as("AC-1: ApplicationContext sobe").isNotNull();

        List<String> tables = jdbcTemplate.queryForList("""
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'lancamentos'
                  AND table_name IN ('lancamento', 'outbox_event')
                ORDER BY table_name
                """, String.class);

        assertThat(tables)
                .as("AC-2: Flyway migra lancamento e outbox_event no schema lancamentos")
                .containsExactly("lancamento", "outbox_event");
    }

    @Test
    void kafkaTemplateParticipaDoBoot() {
        assertThat(kafkaTemplate)
                .as("AC-1: KafkaAutoConfiguration sobe (KafkaTemplate presente)")
                .isNotNull();
    }
}
