import { z } from "zod";

const Status = z.enum(["open", "final", "cut"]);

const Source = z.strictObject({
  node: z.string(),
  output: z.string(),
});

const Utterance = z.strictObject({
  text: z.string(),
});

export type Question = {
  text: string;
  asked: "spoken" | "typed";
  name?: string;
  reference?: string;
};

export type Answer = {
  in_reply_to: string;
  text: string;
};

const WaitingQuestion = z.strictObject({
  id: z.string(),
  item: z.string(),
  text: z.string(),
  due: z.number(),
});

const State = z.strictObject({
  waiting: z.array(WaitingQuestion),
});
export type State = z.infer<typeof State>;

const Configuration = z.strictObject({});

const Start = z.strictObject({
  type: z.literal("start"),
  protocol: z.int(),
  node: z.string(),
  configuration: Configuration,
  next_output: z.int(),
  state: State.nullable(),
  continued: z.boolean(),
  time: z.number(),
});
export type Start = z.infer<typeof Start>;

const Input = z.strictObject({
  type: z.literal("input"),
  entry: z.int(),
  input: z.literal("utterance"),
  id: z.string(),
  time: z.number(),
  from: Source,
  item: z.string(),
  status: Status,
  content: Utterance,
});

const Ask = z.strictObject({
  text: z.string(),
  name: z.string(),
  reference: z.string(),
});

const Call = z.strictObject({
  type: z.literal("call"),
  function: z.literal("ask"),
  argument: Ask,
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

export const toPlugin = z.discriminatedUnion("type", [
  Start,
  Input,
  Call,
  Rejected,
  Time,
  Ended,
  Stop,
]);

type Ready = {
  type: "ready";
  plugin: string;
  version: string;
  protocol: number;
};

type Output = {
  type: "output";
  number: number;
  output: "question" | "answer";
  item: string;
  status: "final";
  content: Question | Answer;
};

type NewState = {
  type: "state";
  state: State;
};

type Done = {
  type: "done";
  input: "utterance";
  entry: number;
  state: State;
};

export type FromPlugin = Ready | Output | NewState | Done;
