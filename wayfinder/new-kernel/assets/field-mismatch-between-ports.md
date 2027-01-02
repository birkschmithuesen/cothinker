# An input requires a field the output sends only sometimes: research

Date: 2027-01-01. Input for a decision, not a decision.

Tags: **[R]** read in the source that owns it. **[T]** tried here with the real tool. **[S]** search excerpt only, page not opened. **[M]** from memory. **[I]** inferred by us.

Most docs sites were blocked. For **[R]** we read the same docs, specs or source files in the owner's public GitHub repository, on the default branch unless the link names another.

## The question

The speech layer's output `utterance` always has `text` and sometimes has `speaker`. An invented plugin, the Vote counter, only wants sentences with a known speaker, so its input requires `speaker`. The types do not fit. Who resolves this, when is it noticed, and how does the Vote counter get only the sentences it wants?

## Short answer

1. **Refusing before the run is the normal answer where the types can express the case.** Of 14 such systems, 9 refuse, 1 warns, and 4 notice only at run time.
2. **The refusal never filters by itself.** Somebody has to write down what happens to the entries without the field: skip, replace with a default, or fail. In most systems that is the receiver's author or the person who wires, not the sender.
3. **Filtering is common in two places.** As a visible step between sender and receiver (Node-RED, NiFi, Kafka Streams), and as a rule on the subscription that the infrastructure applies (SNS, EventBridge, Pub/Sub, Service Bus, ROS 2).
4. **Joining the two is rare.** The broker filters we read do not feed a type check: after "only entries with `speaker`", nothing knows that `speaker` is now always there. Only programming languages, WDL, CWL and Relay make that link. Our setup check needs it, or it still refuses the wire after the filter.
5. **Dropped messages are often invisible.** Exceptions worth copying: NiFi, Spring Integration, Amazon SNS, Dagster, Relay.

So "refuse at wiring time" is well supported. "Filter in a separate visible step" is one of two common answers, and there is real evidence against it (see [Evidence against](#evidence-against-refuse-and-filter-in-a-separate-step)).

## What our kernel does today

- The setup check refuses this wire: `content.speaker is not always sent, but the input requires it` (`kernel/src/types.rs`, `fields_fit`). [R]
- If the input makes `speaker` optional, the wire fits. **It also fits an output that never has a `speaker` at all.** `tests/test_setup_check.py` lists that case as accepted. [R]
- On delivery the kernel already shapes each entry for the input: it removes fields the input did not ask for (`kernel/src/meeting/delivery.rs`). It does not skip entries by content. [R]
- Two rules per input that the kernel applies are already planned but not built: **read mode** (glossary), and "final only" (ticket Plugin definition; parked in Revisit the provisional answers of the first build). [R]

## Comparison

"Required against optional" means: the receiver requires the field, the sender declares it optional.

| System | Required against optional | When noticed | Who fixes it | Where filtering happens | Are dropped messages visible? |
|---|---|---|---|---|---|
| Avro | Incompatible [R][T] | Schema check if one is run, else per message | Receiver: default or nullable | Not part of it | – |
| Confluent Schema Registry (JSON Schema) | Incompatible change [R] | When a schema is registered | Whoever changes the schema | Not part of it | – |
| JSON Schema, `jsonsubschema` | Not a subschema [T] | When the check is run | Either side | Not part of it | – |
| Protocol Buffers | proto2: the message counts as incomplete, but Python parsed it without an error [T]. proto3: `required` does not exist [R] | Per message, if the code asks | Receiver's code | Receiver's code | Up to the receiver |
| Pact | Optional can't be expressed [R] | In the tests of both sides | Both, per example | Receiver's code | Up to the receiver |
| GraphQL | Refused [R][T] | Validation, before the run | Whoever writes the query, or a default | Relay: receiver marks the field | Relay: receiver picks silent, log or throw |
| WDL (workflows) | Refused [R][T] | Static check | Person who wires | `select_all`, `select_first` at the wire | No |
| CWL (workflows) | Warning, then the step fails [R][T] | Warning before, failure at run time | Person who wires | `pickValue` on the step input | No |
| Haystack (pipelines) | Refused at `connect()` [R][T] | Wiring | Either side, or an adapter component | A component | – |
| Dagster | Value is `None`: step fails. Output not sent: step is skipped [T] | Run time | Receiver, or sender by not sending | The sender does not send | Yes, a "skipped" event [T] |
| Apache Beam | Strict cast refuses. `Convert` ignores it [R] | Building the pipeline | Person who builds the pipeline | A filter step | Not checked |
| Flink SQL | Accepted, then an error per row [R] | Run time | Person who runs the job, by a setting | The platform, if set to `DROP` | No, "silently" |
| Spark SQL | Accepted, a not-null check is added [R] | Run time | Person who writes the query | The query | – |
| NiFi | Wires are not checked for fields [R] | Per message | Person who wires | Processor in the flow | Yes, a named exit that must be wired or closed |
| Node-RED | Wires are not checked [M] | Never, or a failure inside a node | Person who wires | `switch` node | No, unless an "otherwise" exit is wired |
| Kafka Streams | Not checked per field [M] | Never, or a failure in the code | Receiver's code | `filter` step in the stream | No |
| Amazon SNS | No type check [I] | Never | Person who subscribes | Broker, filter on the subscription | Yes, a count per reason [S] |
| EventBridge | No type check [I] | Never | Person who writes the rule or pipe | Broker, pattern on the rule or pipe | Partly, see details |
| Google Pub/Sub | No type check [I] | Never | Person who creates the subscription | Broker, filter on the subscription | Only as a number [S] |
| ROS 2 / DDS | Most releases have no optional fields [R] | – | Receiver | Middleware, filter in the receiver's options | No [S] |
| TypeScript, Rust | Refused [R][T] | Compile time | Receiver or the code in between | `filter` with a type guard, `filter_map` | No |

The 14 that can express the case: Avro, Confluent, JSON Schema, GraphQL, WDL, Haystack, Beam, TypeScript and Rust refuse before the run; CWL warns; proto2, Dagster, Flink and Spark notice at run time at the earliest. The sample is ours, so read it as a tendency, not a statistic.

## Details

### 1. Schema systems

**Avro.** An optional field is a union with null.
- The spec decides per value. If the writer's type is a union and the reader's is not, the value's own branch counts: a string can be read, a null signals an error. If the field is missing from the writer's schema, the reader's default is used, and without one an error is signalled. [R] https://github.com/apache/avro/blob/main/doc/content/en/docs/%2B%2Bversion%2B%2B/Specification/_index.md
- The static check is stricter. The reader must be able to read every branch of the writer's union. [R] https://github.com/apache/avro/blob/main/lang/java/avro/src/main/java/org/apache/avro/SchemaCompatibility.java
- Tried with the Python library 1.12.2: the static check says incompatible, and the reader refuses even an entry that has a speaker. [T]
- The built-in way out is a **default on the reader's side**, not a filter.

**Confluent Schema Registry.** It compares versions of one schema over time, not two ports, but the rule is the same.
- For JSON Schema, making a field newly required is a difference the code does not list as compatible. With a default it is compatible. [R] https://github.com/confluentinc/schema-registry/blob/master/json-schema-provider/src/main/java/io/confluent/kafka/schemaregistry/json/diff/SchemaDiff.java and https://github.com/confluentinc/schema-registry/blob/master/json-schema-provider/src/main/java/io/confluent/kafka/schemaregistry/json/diff/ObjectSchemaDiff.java
- The default mode, `BACKWARD`, allows deleting fields and adding optional fields, and consumers upgrade first. [S] https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html

**JSON Schema.** The language has no compatibility check of its own. IBM's `jsonsubschema` tests whether every valid document of one schema is also valid for the other, and names checks between components as a use. [R] https://github.com/IBM/jsonsubschema Our case gives `False`; with `speaker` optional on the input it gives `True`. [T] Our `fits` follows the same idea.

**Protocol Buffers.** The strongest voice against required fields.
- "Required fields are so problematic they were removed from proto3 and editions." Required-ness belongs in the application layer. A stale reader "may reject or drop" messages without the field. [R] https://github.com/protocolbuffers/protocolbuffers.github.io/blob/main/content/programming-guides/proto2.md
- The advice is to write `// required` as a comment, because nobody knows how long a type will live. [R] https://github.com/protocolbuffers/protocolbuffers.github.io/blob/main/content/best-practices/dos-donts.md
- Tried with the Python library 7.37.1: a proto2 reader that requires `speaker` parsed the message without it and raised nothing. Only `IsInitialized()` returned false. [T] So even `required` may pass unnoticed.
- The reason is about types that live for years with readers and writers of different ages. Our setup check sees both plugin definitions just before the meeting, so the reason carries over only in part. [I]

**Pact (consumer-driven contracts).** The receiver writes examples of what it needs; the sender is tested against them.
- Optional is left out on purpose. If the receiver says "`name` may be there" and the sender really sends `firstname`, "no test will ever fail to tell you that you've made an incorrect assumption". [R] https://github.com/pact-foundation/docs.pact.io/blob/master/website/docs/faq.md
- The advice is one example with the field and one without. [R] https://github.com/pact-foundation/docs.pact.io/blob/master/website/docs/recipes/optional.md
- This is exactly the hole in our check when a receiver makes the field optional.

**GraphQL and Relay.** The closest match we found to "the receiver declares it, the platform applies it".
- "In general a nullable variable cannot be passed to a non-null argument." The exception is a default on either side. [R] https://github.com/graphql/graphql-spec/blob/main/spec/Section%205%20--%20Validation.md Tried: refused at validation. [T]
- Relay lets the receiver mark a nullable field with `@required`. The receiver's generated type then says the field is always there. The receiver **must** pick what happens when it is missing: `NONE` (expected) and `LOG` drop the surrounding object, `THROW` fails. The mark is local to the one receiver. [R] https://github.com/facebook/relay/blob/main/website/docs/guides/required-directive.mdx

### 2. Typed graphs

**WDL.** Tasks declare typed inputs and outputs; a workflow connects them.
- Optional to required "is not allowed". `select_first` supplies a fallback, `select_all` removes the missing values from a list and returns the non-optional type. [R] https://github.com/openwdl/wdl/blob/wdl-1.2/SPEC.md
- `miniwdl` 1.16.0 refuses our case and names the fixes in the message: "Expected String instead of String? -- to coerce T? X into T, try select_first…". It also offers `--no-quant-check` for older code. [T]

**CWL.**
- `cwltool` has three results: pass, warning, exception. If only some of the source's types fit, it warns. [R] https://github.com/common-workflow-language/cwltool/blob/main/src/cwltool/checker.py
- Our case: "Source 'speaker' of type ["null", "string"] may be incompatible", then "is valid CWL", then the run fails with "Missing required input parameter 'speaker'". [T] This is the "cannot tell: allow and check at run time" our ADR "Errors at build time, not run time" dropped.
- `pickValue` on a step input picks the non-null values, and checkers should work out the type after it. [R] https://github.com/common-workflow-language/cwl-v1.2/blob/main/Workflow.yml

**Haystack.**
- `connect()` checks the types before anything runs. [R] https://github.com/deepset-ai/haystack/blob/main/docs-website/docs/concepts/pipelines.mdx An optional sender needs every one of its types to fit the receiver. [R] https://github.com/deepset-ai/haystack/blob/main/haystack/core/type_utils.py
- Version 3.6.0 refuses our case: "their declared input and output types do not match". With the check switched off, the receiver ran with `None` and no error was raised. [T]
- Newer versions convert some types at the wire to "eliminate common glue components". [R] https://github.com/deepset-ai/haystack/blob/main/docs-website/docs/concepts/pipelines/smart-pipeline-connections.mdx

**Dagster.** Two different results, both tried with 1.13.35. [T]
- The sender returns an optional value and it is `None`: the receiver's step fails its type check at run time.
- The sender declares the output as not required and does not send it: the receiver's step is **skipped**, and the run succeeds with a visible "skipped" event. The docs use this for branches. [R] https://github.com/dagster-io/dagster/blob/master/docs/docs/guides/build/ops/graphs.md

**Apache Beam.**
- `Cast.widening` reports "Can't cast nullable field to non-nullable field" while the pipeline is built. `Cast.narrowing` allows it. [R] https://github.com/apache/beam/blob/master/sdks/java/core/src/main/java/org/apache/beam/sdk/schemas/transforms/Cast.java
- `Convert` ignores optional against required; a note in the source says "Properly handle nullable" is still to do. [R] https://github.com/apache/beam/blob/master/sdks/java/core/src/main/java/org/apache/beam/sdk/schemas/utils/ConvertHelpers.java
- A step may have several outputs, so a sender can split its stream. [R] https://github.com/apache/beam/blob/master/website/www/site/content/en/documentation/programming-guide.md

**Flink and Spark.** The platform applies the receiving table's rule.
- Flink has a setting for null values in a `NOT NULL` column. Default `ERROR`: a run-time exception. `DROP`: "Drop records silently". [R] https://github.com/apache/flink/blob/master/flink-table/flink-table-api-java/src/main/java/org/apache/flink/table/api/config/ExecutionConfigOptions.java This is the plainest example of a requirement that turns into a filter. It is not the default.
- Spark wraps the value in a not-null check unless the old write policy is set. [R] https://github.com/apache/spark/blob/master/sql/catalyst/src/main/scala/org/apache/spark/sql/catalyst/analysis/TableOutputResolver.scala

**NiFi.** The best model for visible dropping.
- `ValidateRecord` sends records to a `valid` or an `invalid` exit, and the record of the second says why. [R] https://github.com/apache/nifi/blob/main/nifi-extension-bundles/nifi-standard-bundle/nifi-standard-processors/src/main/java/org/apache/nifi/processors/standard/ValidateRecord.java `RouteOnAttribute` always has an `unmatched` exit. [R] https://github.com/apache/nifi/blob/main/nifi-extension-bundles/nifi-standard-bundle/nifi-standard-processors/src/main/java/org/apache/nifi/processors/standard/RouteOnAttribute.java
- A processor can't start until every exit is wired or set to "auto-terminate". The listed start conditions say nothing about schemas. [R] https://github.com/apache/nifi/blob/main/nifi-docs/src/main/asciidoc/user-guide.adoc So throwing something away is a choice somebody made on the canvas.

**Node-RED.** The `switch` node has an "is not null" rule that is also false for a missing property. [R] https://github.com/node-red/node-red/blob/master/packages/node_modules/@node-red/nodes/core/function/10-switch.js An "otherwise" rule catches the rest, if somebody adds it. [R] https://github.com/node-red/node-red/blob/master/packages/node_modules/@node-red/nodes/locales/en-US/function/10-switch.html

**Kafka.** In Kafka Streams, records that fail a `filter` "are dropped". [R] https://github.com/apache/kafka/blob/trunk/streams/src/main/java/org/apache/kafka/streams/kstream/KStream.java Kafka Connect puts a `Filter` with a predicate into the connector's settings, which is a filter on the wire. [R] https://github.com/apache/kafka/blob/trunk/docs/kafka-connect/user-guide.md

### 3. Filters applied by the infrastructure

The filter usually belongs to the **subscription**, a separate object that joins sender and receiver. In our words that is closer to the wire than to the input. In ROS 2 it sits in the receiver's own code.

**EventBridge.**
- `{"exists": true}` matches events that have the field. It works only on the innermost fields, not on objects. [R] https://github.com/aws/event-ruler/blob/main/README.md
- A pipe joins one source and one target and carries its own filter. [R] https://github.com/boto/botocore/blob/develop/botocore/data/pipes/2015-10-07/service-2.json If an SQS message does not pass, the pipe removes it from the queue. [S] https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-pipes-event-filtering.html
- Classic buses count matched events only. Newer subscribers count `FilterEvaluated` and `FilterMatched`, so a filter that never matches can be seen. [S] https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-custom-bus-subscribers.html

**Amazon SNS.**
- The filter policy is a setting of the subscription, "that lets your subscriber receive only a subset of messages". [R] https://github.com/boto/botocore/blob/develop/botocore/data/sns/2010-03-31/service-2.json
- `"exists": true` needs a value that is not null and not empty. [S] https://docs.aws.amazon.com/sns/latest/dg/attribute-key-matching.html
- `NumberOfNotificationsFilteredOut` counts rejected messages, with separate counts for "no attributes" and "invalid attributes". Filtered messages do not count as failed. [S] https://docs.aws.amazon.com/sns/latest/dg/sns-monitoring-using-cloudwatch.html

**Google Pub/Sub.**
- The filter is a field of the subscription and sees only the attributes, not the content. [R] https://github.com/googleapis/googleapis/blob/master/google/pubsub/v1/pubsub.proto
- `attributes:name` tests that an attribute is there. Messages that do not match are acknowledged automatically and can be counted in a metric. A filter can't be changed later. [S] https://docs.cloud.google.com/pubsub/docs/subscription-message-filter

**Azure Service Bus.** A subscription's SQL filter knows `EXISTS(property)`. Filters can't read the message body. [R] https://github.com/MicrosoftDocs/azure-docs/blob/main/articles/service-bus-messaging/topic-filters.md Errors while a filter runs can go to a dead-letter queue. [R] https://github.com/MicrosoftDocs/azure-docs/blob/main/articles/service-bus-messaging/service-bus-dead-letter-queues.md That is a broken filter, not an ordinary non-match.

**CloudEvents.** The subscription spec has a `filters` property. An event that fails "MUST NOT be sent to the sink". [R] https://github.com/cloudevents/spec/blob/main/subscriptions/spec.md The optional SQL dialect has `EXISTS`. [R] https://github.com/cloudevents/spec/blob/main/cesql/spec.md

**ROS 2 and DDS.**
- "The content filter is defined in the subscription side, publishers don't need to be configured in any special way." For a filtered message, the receiver's callback "is not issued". [R] https://github.com/ros2/ros2_documentation/blob/jazzy/source/Tutorials/Demos/Content-Filtering-Subscription.rst
- If the middleware does not support filters, the subscription is still made and **everything arrives**. The receiver has to ask whether its filter is active. [R] same page. A lesson for us: a filter that is not applied must be an error.
- Filtered samples do not count as "lost" in the DDS wire protocol. [S] https://issues.omg.org/issues/DDSIRTP25-2
- Optional fields: the message parser of the releases Humble, Jazzy and Kilted has none. The Lyrical release and the current branch accept `@optional`. [R] https://github.com/ros2/rosidl/blob/lyrical/rosidl_adapter/rosidl_adapter/parser.py and https://github.com/ros2/rosidl/blob/rolling/rosidl_adapter/CHANGELOG.rst Before that, standard messages use a marker value, such as `-1` in a covariance field for "no estimate". [R] https://github.com/ros2/common_interfaces/blob/rolling/sensor_msgs/msg/Imu.msg

### 4. Programming languages

**TypeScript.** With `strictNullChecks`, a possibly missing value is an error where a real one is expected. [R] https://github.com/microsoft/TypeScript-Website/blob/v2/packages/tsconfig-reference/copy/en/options/strictNullChecks.md A filter with a type guard gives the narrower type. [R] https://github.com/microsoft/TypeScript-Website/blob/v2/packages/documentation/copy/en/handbook-v2/Narrowing.md

Tried with 6.0.3 [T]:

```ts
const b: Spoken[] = sent.filter((u) => u.speaker !== undefined);                // error TS2322
const c: Spoken[] = sent.filter((u): u is Spoken => u.speaker !== undefined);   // fits
```

Even where the compiler can read the filter, the author has to state what it proves.

**Rust.** "You have to convert an `Option<T>` to a `T` before you can perform `T` operations with it." [R] https://github.com/rust-lang/book/blob/main/src/ch06-01-defining-an-enum.md Our case is error E0308. [T] `filter_map` skips and unwraps in one step. [R] https://github.com/rust-lang/rust/blob/master/library/core/src/iter/traits/iterator.rs

### 5. Names for these things

| Pattern | Meaning | In our words |
|---|---|---|
| Message Filter | Part of the messaging system; passes matching messages on and discards the rest [S] https://www.enterpriseintegrationpatterns.com/patterns/messaging/MessageRoutingIntro.html | A filter plugin node, or the kernel |
| Selective Consumer | Built into the receiver [S] same site | The plugin skips, or its input declares the filter |
| Tolerant Reader | Takes only what it needs and fails only when it can't go on [S] http://servicedesignpatterns.com/WebServiceEvolution/TolerantReader | The input makes the field optional |

- Apache Camel offers both forms of the Selective Consumer: a selector the broker applies, or its filter step. [R] https://github.com/apache/camel/blob/main/core/camel-core-engine/src/main/docs/modules/eips/pages/selective-consumer.adoc
- Spring Integration's filter drops by default, but since version 6.1 it logs a warning. It can also throw, or send the rest to a discard channel. "The goal of the framework is to not be completely silent, by default." [R] https://github.com/spring-projects/spring-integration/blob/main/src/reference/antora/modules/ROOT/pages/filter.adoc

## Who is responsible

No source we read names one owner for both sides. The pattern across them [I]:

- **The sender** owns what it promises. It should not promise `speaker` if it can't keep it.
- **The receiver** owns what it needs. Only it knows that a sentence without a speaker is useless to it.
- **The check** owns the comparison and says no. It does not pick the fix.
- **The gap** is closed by the receiver's author (Avro, Relay, ROS 2) or by the person who wires (WDL, CWL, NiFi, Node-RED, the cloud brokers). The sender closes it only by splitting its output (Dagster, Beam).

## Common and rare

| Approach | How common |
|---|---|
| Refuse before the run | Common wherever types know "optional" |
| Explicit filter step between the two | Common in graph and stream tools |
| Filter on the subscription, applied by the broker | Common in cloud messaging |
| Default value instead of a filter | Common in schema systems (Avro, Confluent, GraphQL, WDL) |
| Receiver makes the field optional and skips | Common; the official advice for Protocol Buffers |
| Receiver declares the requirement, the platform drops, and the type check knows | Rare: Relay. CWL's `pickValue` comes close, for lists |
| A requirement alone turns into a silent filter | Rare: Flink with `DROP`. Dagster skips visibly when nothing is sent |
| Warn and run anyway | Rare: CWL |

## Evidence against "refuse, and filter in a separate step"

- **Protocol Buffers** moved away from required fields after long use and leaves the check to the receiver's code.
- **Dagster** skips the receiver without anyone adding a step, and shows the skip.
- **Every cloud broker here** filters on the subscription, not in a separate step. Filtered messages count as normal, not as errors.
- **Haystack** added automatic conversions so that people need fewer glue components.
- **Many small filters are harder to follow.** A paper on the Enterprise Integration Patterns site says the logic spreads out and is harder to test and debug. [S] https://www.enterpriseintegrationpatterns.com/docs/integrationpatterns_biztalk.pdf
- **The separate-step tools have one ready-made, configurable filter** that accepts any message. Our ports have fixed types, so we can't copy that directly (option B).

## Points that affect every filter in our system

All **[I]**, from reading the kernel and the glossary.

1. **The check must learn from the filter.** The rule could be: an optional output field fits a required input field if the entries without it are skipped. A field the output *never* has must still be refused. That keeps the protection the Pact docs describe.
2. **An item has versions.** An `open` version may have a speaker while the `final` one has none, or the other way round. Filtering entry by entry could leave the receiver with an `open` version that never ends. A rule is needed, for example: decide on the finished version only.
3. **`continues` can point to a skipped utterance.** The receiver then gets the name of an item it never saw.
4. **Skipped entries stay in the meeting log.** The record is complete; only the delivery differs. What is missing is a count per wire, so that "0 of 412 sentences had a speaker" can be seen during a meeting.
5. **A skip is not a drop notice.** A drop notice says the sender broke its own port's type. Here the sender did nothing wrong.

## Options

### A. Refuse, and the receiver makes the field optional and skips

The Vote counter declares `speaker` as optional and ignores sentences without one.

- **For:** works today with no kernel change. The plugin sees every version and can handle points 2 and 3 itself. It can also count what it skipped and show that in its state. Backed by Protocol Buffers and Tolerant Reader.
- **Against:** the plugin definition no longer says what the plugin needs. The check then accepts an output that never has a speaker, and the Vote counter sits at zero without an error. Every author writes the same skip code, and an author who forgets gets a wrong result without an error.

### B. Refuse, and use a filter plugin node

A plugin "Known speakers only" takes `speaker` as optional and sends it as required.

- **For:** no kernel change. Visible in the graph, and both wires fit by the existing rule. This is the "small adapter plugin" the ADR "Errors at build time, not run time" already names. Backed by NiFi, Node-RED, Kafka Streams and the Message Filter pattern.
- **Against:** types are fixed in the plugin definition, and there is no "any" type. So each output type and each field needs its own filter plugin, which must list every field it passes on. Each one is a process of its own. Each passed sentence is logged twice, with a new ID and a new `from`. The filter must also pass on `item` and `status` correctly. Much effort for "has a speaker".

### C. A filter declared on the input, applied by the kernel

The input still requires `speaker` and adds "skip entries without it". The kernel skips them.

- **For:** the definition states the true need. The check stays strict, including for outputs that never have the field. Written once, no skip code. Fits the planned read mode and "final only", which are also rules per input. Backed by Relay (closest match) and by ROS 2 for the place.
- **Against:** new work in the kernel, the plugin definition and the setup check. The filter is not visible in the graph unless the UI draws it. Points 2 and 3 become kernel rules. It can grow: "has a field" today, "speaker is voice-1" tomorrow. The brokers show how large such filter languages get. Flink's silent `DROP` shows what to avoid.

### D. A filter on the wire, written in the setup

The setup says: on this wire, only entries with `speaker`.

- **For:** the person who wires decides and sees it. The same plugin can be wired with or without. The refusal message could offer it as the fix. Backed by the cloud brokers, EventBridge pipes and Kafka Connect, where this is the most common place.
- **Against:** the Vote counter *always* needs a speaker, so every setup repeats the same filter. A wire now does more than link, which strains the ADR "One kind of wire". The setup format changes, and the kernel work and points 2 and 3 are as in C.

### E. Deliver anyway and fail at run time

- **For:** the least work, and nothing blocks the meeting's start. Spark and Flink's default do it.
- **Against:** contradicts the ADR "Errors at build time, not run time", which dropped this on purpose. It fails on ordinary data, not on a mistake. CWL shows the result: a warning few will read, then a failed run.

### F. The sender splits its output

The speech layer, or a plugin behind it, offers a second output for sentences with a known speaker, where `speaker` is required.

- **For:** no kernel change, all wires fit. The ticket Output envelope already says a plugin splits different data across several outputs. Backed by Dagster, Beam and NiFi's exits.
- **Against:** the sender must guess what receivers need. It does not scale past one or two fields: each field doubles the combinations. Entries appear twice in the meeting log.

### G. A default value, such as `speaker: unknown`

- **For:** the built-in way out in Avro, GraphQL and WDL.
- **Against:** wrong here. The Vote counter would count votes by "unknown". It fits fields where a neutral value exists.

## What the evidence supports best

Not a decision.

- **Keeping the refusal** has the strongest support, and it matches our ADRs. **E** has the weakest.
- **The fix should be written down by someone, and skipping should be countable.** NiFi, Spring Integration, Relay and SNS all point there.
- **Between A, B, C and D the evidence is split.** B is best supported by graph tools, D by brokers, A by schema practice. C has the fewest examples, but its closest example, Relay, solves our exact problem.
- **For this case, C fits the need best on paper [I]:** the need belongs to the plugin, not to one setup, and the check loses nothing. Its price is kernel work for a case we have met once, in an invented plugin.
- **A costs nothing today.** Its real weakness is one rule in our own check: an optional input field that the output never has is accepted silently. A notice at wiring time ("this input can use `speaker`, but the output never sends it") would close most of that gap, whichever option is chosen.
- **The refusal message could name the fixes**, as `miniwdl` does. Today it only names the problem.

## What we could not confirm

- **Published docs pages.** The sites of Avro, Protocol Buffers, AWS, Google Cloud, Confluent, NiFi, ROS 2 and Enterprise Integration Patterns were blocked. Released versions may differ from the default branches we read.
- **Everything marked [S].** In particular the SNS and Pub/Sub counts, the EventBridge counters, and the DDS "not lost" rule.
- **Flink, Spark and Beam** were read, not run. We did not check what Beam's `Convert` does at run time with a missing value.
- **Kafka Streams:** there is a `dropped-records` metric, but we could not confirm whether it counts records removed by `filter`.
- **ROS 2:** whether a content filter can test an `@optional` field, and whether sender and receiver still connect when only one side marks a field optional. The DDS filter grammar was not read.
- **Brokers:** whether any of them warns when a filter names a field that no sender ever sends. We found no such check, but did not search for it in depth.
- **Unreal Blueprints:** excerpts only. Wires that do not fit are refused with a reason, and some are fixed by an automatic conversion node. [S] https://dev.epicgames.com/documentation/en-us/unreal-engine/connecting-nodes-in-unreal-engine Nothing found on optional values.
- **People:** no source tests which option is easiest to understand for someone who wires a setup without writing code. That is our main user, so this gap matters.
- **Demand:** we know one case, and it is invented. How often real plugins will need it is unknown.
