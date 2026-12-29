import { readFileSync } from "node:fs";
import { createNanuQuant } from "./index.mjs";
const nq = createNanuQuant(
  readFileSync(new URL("./nanuquant.wasm", import.meta.url)),
);
export default nq;
