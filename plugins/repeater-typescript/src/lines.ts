export async function* linesFromKernel(): AsyncGenerator<string, undefined> {
  let unfinished = "";
  for await (const chunk of process.stdin.setEncoding("utf8")) {
    const lines = `${unfinished}${chunk}`.split("\n");
    unfinished = lines.pop() ?? "";
    yield* lines;
  }
}
