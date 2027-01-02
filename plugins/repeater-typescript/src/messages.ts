import { z } from "zod";

const Status = z.enum(["open", "final", "cut"]);

const Source = z.strictObject({
  node: z.string(),
  output: z.string(),
});

const Start = z.strictObject({
  type: z.literal("start"),
  protocol: z.int(),
  node: z.string(),
  configuration: z.json(),
  next_output: z.int(),
  state: z.json(),
  continued: z.boolean(),
  time: z.number(),
});

const Input = z.strictObject({
  type: z.literal("input"),
  entry: z.int(),
  input: z.string(),
  id: z.string(),
  time: z.number(),
  from: Source,
  item: z.string(),
  status: Status,
  content: z.json(),
});

const Call = z.strictObject({
  type: z.literal("call"),
  function: z.string(),
  argument: z.json(),
  time: z.number(),
});

const Rejected = z.strictObject({
  type: z.literal("rejected"),
  what: z.enum(["output", "state"]),
  number: z.int().nullable(),
  reason: z.string(),
});

const Time = z.strictObject({
  type: z.literal("time"),
  time: z.number(),
});

const Ended = z.strictObject({
  type: z.literal("ended"),
});

const Stop = z.strictObject({
  type: z.literal("stop"),
});

const Pause = z.strictObject({
  type: z.literal("pause"),
  time: z.number(),
});

const Resume = z.strictObject({
  type: z.literal("resume"),
  time: z.number(),
});

export const toPlugin = z.discriminatedUnion("type", [
  Start,
  Input,
  Call,
  Rejected,
  Time,
  Ended,
  Stop,
  Pause,
  Resume,
]);
export type ToPlugin = z.infer<typeof toPlugin>;

const Ready = z.strictObject({
  type: z.literal("ready"),
  plugin: z.string(),
  version: z.string(),
  protocol: z.int(),
});

const Output = z.strictObject({
  type: z.literal("output"),
  number: z.int(),
  output: z.string(),
  item: z.string(),
  status: Status,
  content: z.json(),
});

const State = z.strictObject({
  type: z.literal("state"),
  state: z.json(),
});

const Done = z.strictObject({
  type: z.literal("done"),
  input: z.string(),
  entry: z.int(),
  state: z.json().optional(),
});

export const fromPlugin = z.discriminatedUnion("type", [
  Ready,
  Output,
  State,
  Done,
]);
export type FromPlugin = z.infer<typeof fromPlugin>;
