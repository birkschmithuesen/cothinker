import { linesFromKernel } from "./lines.ts";
import {
  type Answer,
  type FromPlugin,
  type Question,
  type Start,
  type State,
  toPlugin,
} from "./messages.ts";

const WAITING_TIME = 2;

class FakeAnswerer {
  node: string;
  nextOutput: number;
  state: State;

  constructor(start: Start) {
    this.node = start.node;
    this.nextOutput = start.next_output;
    this.state = start.state ?? { waiting: [] };
  }

  writeDown(item: string, question: Question, time: number): void {
    this.state.waiting.push({
      id: `${this.node}:${this.nextOutput}`,
      item,
      text: question.text,
      due: time + WAITING_TIME,
    });
    this.sendOutput("question", item, question);
  }

  answerUntil(time: number): void {
    const waiting = this.state.waiting;
    const due = waiting.filter((question) => question.due <= time);
    if (due.length === 0) {
      return;
    }
    for (const question of due) {
      const answer: Answer = {
        in_reply_to: question.id,
        text: `Fixed answer to: ${question.text}`,
      };
      this.sendOutput("answer", `a-${question.item}`, answer);
    }
    this.state.waiting = waiting.filter((question) => question.due > time);
    send({ type: "state", state: this.state });
  }

  sendOutput(
    output: "question" | "answer",
    item: string,
    content: Question | Answer,
  ): void {
    send({
      type: "output",
      number: this.nextOutput,
      output,
      item,
      status: "final",
      content,
    });
    this.nextOutput += 1;
  }
}

function send(message: FromPlugin): void {
  console.log(JSON.stringify(message));
}

async function main(): Promise<void> {
  const lines = linesFromKernel();
  const firstLine = await lines.next();
  const start = toPlugin.parse(JSON.parse(firstLine.value ?? ""));
  if (start.type !== "start") {
    console.error(`The first message has to be start, not ${start.type}`);
    process.exit(1);
  }
  const answerer = new FakeAnswerer(start);
  send({
    type: "ready",
    plugin: "cothinker/fake-answerer-typescript",
    version: "0.1.0",
    protocol: 1,
  });
  for await (const line of lines) {
    const message = toPlugin.parse(JSON.parse(line));
    if (message.type === "stop") {
      break;
    }
    if (message.type === "input") {
      const text = message.content.text;
      if (message.status === "final" && text.endsWith("?")) {
        answerer.writeDown(
          `q-${message.item}`,
          { text, asked: "spoken" },
          message.time,
        );
      }
      send({
        type: "done",
        input: message.input,
        entry: message.entry,
        state: answerer.state,
      });
    } else if (message.type === "call") {
      const typed = message.argument;
      answerer.writeDown(
        `q-${typed.reference}`,
        { ...typed, asked: "typed" },
        message.time,
      );
      send({ type: "state", state: answerer.state });
    } else if (message.type === "time") {
      answerer.answerUntil(message.time);
    }
  }
}

await main();
