// Copyright (C) 2026 MAX JEISON PRASS TECNOLOGIA LTDA (CNPJ 26.360.770/0001-39)
// All rights reserved.
// PROPRIETARY AND CONFIDENTIAL.
// No part of this software may be reproduced, distributed, or transmitted
// in any form or by any means without express written permission.

package com.maxjeison.cashflow.lancamentos.infra.persistence;

import javax.sql.DataSource;

import org.jdbi.v3.core.Jdbi;
import org.jdbi.v3.sqlobject.SqlObjectPlugin;
import org.springframework.boot.autoconfigure.AutoConfiguration;
import org.springframework.boot.autoconfigure.condition.ConditionalOnBean;
import org.springframework.boot.autoconfigure.jdbc.DataSourceAutoConfiguration;
import org.springframework.context.annotation.Bean;

/**
 * Auto-configuração JDBI do microsserviço A (ADR-0006/0008 — SQL leve, sem ORM).
 *
 * <p>Expõe o {@link Jdbi} (com {@link SqlObjectPlugin}) e o
 * {@link LancamentoRepository} (SQL Object) como beans do contexto. Condicionada à
 * presença do {@link DataSource} para não ativar no teste CDC DB-free
 * ({@code LancamentoCriadoBase}), que exclui {@code DataSourceAutoConfiguration} e
 * fornece um mock do repositório no config de teste.
 */
@AutoConfiguration(after = DataSourceAutoConfiguration.class)
@ConditionalOnBean(DataSource.class)
public class JdbiAutoConfiguration {

    @Bean
    public Jdbi jdbi(DataSource dataSource) {
        return Jdbi.create(dataSource).installPlugin(new SqlObjectPlugin());
    }

    @Bean
    public LancamentoRepository lancamentoRepository(Jdbi jdbi) {
        return jdbi.onDemand(LancamentoRepository.class);
    }
}
