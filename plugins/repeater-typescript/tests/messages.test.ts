import { readdirSync, readFileSync } from "node:fs";
import { expect, test } from "vitest";
import { fromPlugin, toPlugin } from "../src/messages.ts";

const samplesFolder = new URL(
  "../../../protocol/samples/plugin/",
  import.meta.url,
);

function samples(folder: string) {
  const path = new URL(`${folder}/`, samplesFolder);
  return readdirSync(path).map((name) => ({
    name,
    message: JSON.parse(readFileSync(new URL(name, path), "utf8")),
  }));
}

test.each(samples("to-plugin"))(
  "rewrites the sample $name to a plugin",
  ({ message }) => {
    const written = JSON.stringify(toPlugin.parse(message));
    expect(JSON.parse(written)).toEqual(message);
  },
);

test.each(samples("from-plugin"))(
  "rewrites the sample $name from a plugin",
  ({ message }) => {
    const written = JSON.stringify(fromPlugin.parse(message));
    expect(JSON.parse(written)).toEqual(message);
  },
);

test.each(samples("to-plugin"))(
  "refuses an unknown field in the sample $name to a plugin",
  ({ message }) => {
    expect(() => toPlugin.parse({ ...message, surprise: 1 })).toThrow(
      "surprise",
    );
  },
);

test.each(samples("from-plugin"))(
  "refuses an unknown field in the sample $name from a plugin",
  ({ message }) => {
    expect(() => fromPlugin.parse({ ...message, surprise: 1 })).toThrow(
      "surprise",
    );
  },
);

test("refuses an unknown field in the source of an input", () => {
  const path = new URL("to-plugin/input-final-utterance.json", samplesFolder);
  const message = JSON.parse(readFileSync(path, "utf8"));
  message.from.surprise = 1;
  expect(() => toPlugin.parse(message)).toThrow("surprise");
});
