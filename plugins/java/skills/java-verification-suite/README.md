# `java-verification-suite`

Skill de verificação pragmática para projetos **Java** (**Spring Boot, Quarkus, Jakarta EE e Java puro**, com **Maven** ou **Gradle**), combinando scripts determinísticos, testes integrados com banco real, testes baseados em propriedades e revisão de gaps.

---

## Motivação: Por que usar `verify` durante o *agentic loop*?

Em fluxos de desenvolvimento assistidos por agentes de IA (*agentic loops*), o maior risco não é o agente não conseguir gerar código — é gerar código **plausível, mas sutilmente quebrado** (um `@Valid` esquecido, um mapeamento JSON/JPA divergente, um `null` propagado ou um edge case de cálculo não tratado).

Usar uma etapa formalizada de **verificação (`verify`) dentro do próprio loop do agente** resolve quatro problemas estruturais:

1. **Fecha o ciclo de feedback com evidência real, não com opinião**
   Sem `verify`, o agente "assume" que o código está certo porque compilou. Ao rodar testes reais (`Testcontainers` / Dev Services / `MockMvc` / `REST Assured` / `jqwik` / `ArchUnit`), o agente recebe falhas concretas e verificáveis em vez de depender de autoavaliação subjetiva.

2. **Reduz variância e aumenta a consistência entre entregas**
   A escolha de *qual* tipo de teste rodar deixa de ser aleatória. A skill aplica uma matriz determinística:
   * **Encanamento** (Controller/Resource → Service/Bean → Repository/DAO) é testado com **integração real**.
   * **Regras complexas** (cálculo, descontos, máquinas de estado) são testadas com **unitários + `jqwik`**.
   * **Arquitetura** (camadas, `@Valid`, isolamento de `@Entity`) é garantida por **`ArchUnit`**.

3. **Evita falsos positivos criados por mocks artificiais**
   Agentes tendem a mockar entidades e DTOs para fazer testes passarem rápido — o que mascara construtores quebrados e invariantes inválidos. A skill impõe **objetos reais completos** e audita isso deterministicamente via `scripts/audit_test_gaps.py`.

4. **Transforma a revisão final em um gate mensurável**
   Em vez de terminar com "pronto, criei os testes", o loop só encerra após:
   * executar a suíte;
   * rodar a auditoria estática de gaps (`audit_test_gaps.py` + `jacoco.xml`, se disponível);
   * reportar bugs reais encontrados (sem mascarar o teste) e gaps priorizados (*High / Medium / Low*).

---

## Como o *agentic loop* fica na prática

```text
[1. Diagnóstico Determinístico]  scripts/detect_project.sh  → identifica framework, deps, Docker, fixtures
               │
               ▼
[2. Estratégia]                  decision-matrix.md         → escolhe o mix ideal + perfil da stack
               │
               ▼
[3. Setup Condicional]           setup-*.md / stack-*.md    → adiciona só o que falta (NullAway opt-in)
               │
               ▼
[4. Implementação dos Testes]    objetos reais completos    → integração + unit/jqwik + ArchUnit
               │
               ▼
[5. Verify & Gap Audit]          mvn verify / gradle check  → execução real
                                 scripts/audit_test_gaps.py → caça mocks proibidos, falta de @Valid e cobertura
                                 gap-review-checklist.md    → revisão semântica e relatório priorizado
```

---

## Stacks suportadas

| Framework | Detecção automática | Guia carregado sob demanda |
| :--- | :--- | :--- |
| **Spring Boot** | `spring-boot` no `pom.xml` / `build.gradle` | `references/stack-spring-boot.md` |
| **Quarkus** | `io.quarkus` no `pom.xml` / `build.gradle` | `references/stack-quarkus.md` |
| **Jakarta EE** | `jakarta.*`, Payara, WildFly, OpenLiberty, Arquillian, MicroShed | `references/stack-jakarta-ee.md` |
| **Java puro** | Fallback sem framework web/DI detectado | Core (`JUnit 5` + `jqwik` + `ArchUnit` + `NullAway`) |

---

## Scripts determinísticos incluídos

* **`scripts/detect_project.sh <project_root>`**
  Retorna um JSON com `framework`, `build_tool`, `java_version`, dependências instaladas, disponibilidade do Docker, pacotes arquiteturais e fixtures existentes.

* **`scripts/audit_test_gaps.py <project_root> [--jacoco caminho/jacoco.xml]`**
  Faz varredura estática em `src/main` e `src/test` detectando:
  * mocks proibidos em `@Entity`, `record`, DTOs, `*Request`, `*Response` e Value Objects;
  * mocks de `Repository`/`DAO` dentro de testes de integração;
  * endpoints mutáveis (`@PostMapping`/`@PutMapping`/`@PatchMapping` e JAX-RS `@POST`/`@PUT`/`@PATCH`) sem `@Valid`/`@Validated`;
  * componentes (`Controller`/`Resource`, `Service`/`Bean`, `Repository`/`DAO`) sem arquivo de teste correspondente;
  * classes abaixo do limite de cobertura via XML do **JaCoCo**.

---

## Exemplos de uso (Prompts)

### 1. Revisar um projeto ou módulo existente
> *"Use a `java-verification-suite` para revisar este projeto Java: rode o diagnóstico, audite os testes existentes em busca de mocks de entidades/DTOs, falta de `@Valid` e componentes sem cobertura, e me entregue um relatório de gaps priorizado (High / Medium / Low)."*

### 2. Usar na etapa de `verify` dentro de um *agentic loop*
> *"Agora execute a etapa de `verify` usando a `java-verification-suite` sobre as alterações que acabamos de fazer: rode a suíte de testes, execute `scripts/audit_test_gaps.py` (com o relatório do JaCoCo se disponível), passe pelo checklist de gaps e reporte qualquer bug real sem mascarar os testes."*

### 3. Usar durante a implementação de uma nova feature
> *"Implemente o endpoint e a regra de cálculo de desconto deste módulo seguindo a `java-verification-suite`: diagnostique a stack primeiro, escolha o mix adequado de testes (integração com banco real para o fluxo HTTP→DB e unitário + `jqwik` para as invariantes de cálculo), construa todos os objetos reais sem mockar entidades/DTOs e valide ao final."*
