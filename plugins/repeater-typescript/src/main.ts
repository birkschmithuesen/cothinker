import { z } from "zod";
import { linesFromKernel } from "./lines.ts";
import { type FromPlugin, toPlugin } from "./messages.ts";

const Count = z.object({ passed_on: z.int() });

function send(message: FromPlugin): void {
  console.log(JSON.stringify(message));
}

function passedOnSoFar(state: unknown): number {
  const count = Count.safeParse(state);
  return count.success ? count.data.passed_on : 0;
}

async function main(): Promise<void> {
  const lines = linesFromKernel();
  const firstLine = await lines.next();
  const start = toPlugin.parse(JSON.parse(firstLine.value ?? ""));
  if (start.type !== "start") {
    console.error(`The first message has to be start, not ${start.type}`);
    process.exit(1);
  }
  let nextOutput = start.next_output;
  let passedOn = passedOnSoFar(start.state);
  send({
    type: "ready",
    plugin: "cothinker/repeater-typescript",
    version: "0.1.0",
    protocol: 1,
  });
  for await (const line of lines) {
    const message = toPlugin.parse(JSON.parse(line));
    if (message.type === "stop") {
      break;
    }
    if (message.type === "input") {
      send({
        type: "output",
        number: nextOutput,
        output: "utterance",
        item: message.item,
        status: message.status,
        content: message.content,
      });
      nextOutput += 1;
      if (message.status === "final") {
        passedOn += 1;
      }
      send({
        type: "done",
        input: message.input,
        entry: message.entry,
        state: { passed_on: passedOn },
      });
    }
  }
}

await main();
