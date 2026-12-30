import { packedHorizon, packedStress, packedSign, packedMoves } from '../adapter';
import { InsufficientDataError, MetricsError } from '../exceptions';
import type { HorizonRisk } from './horizon';

export function tryMoves(data: number[], source: number, attempts: number): number[] | undefined {
  if (attempts < 2 || data.length + Math.max(data.length, 2 * attempts) >= 2 ** 28 ||
      !Reflect.get(globalThis, 'WebAssembly') || typeof atob !== 'function') return undefined;
  try {
    const scores = packedMoves(data, source, attempts);
    if (scores.length !== attempts * 2) throw new Error('Unexpected Blood drawdown layout');
    return scores;
  } catch (error) {
    if (error instanceof Error && error.name === 'MetricsError') throw new MetricsError(error.message);
    if (error instanceof Error && (error.name === 'CompileError' || error.name === 'LinkError')) return undefined;
    if (error instanceof RangeError && /memory|allocation/i.test(error.message)) return undefined;
    throw error;
  }
}

export function trySign(data: number[]): [-1 | 0 | 1, 'blood_sum' | 'exact_sum'] | undefined {
  if (data.length < 32 || data.length >= 2 ** 27 || !Reflect.get(globalThis, 'WebAssembly') || typeof atob !== 'function') {
    return undefined;
  }
  try {
    const [relation, code] = packedSign(data);
    if ((code !== 1 && code !== 3) || (relation !== -1 && relation !== 0 && relation !== 1)) {
      throw new Error('Unexpected Blood sign result');
    }
    return [relation, code === 3 ? 'blood_sum' : 'exact_sum'];
  } catch (error) {
    if (error instanceof Error && (error.name === 'CompileError' || error.name === 'LinkError')) return undefined;
    if (error instanceof RangeError && /memory|allocation/i.test(error.message)) return undefined;
    throw error;
  }
}

export function tryHorizon(
  data: number[], horizon: number, confidence: number,
): HorizonRisk | undefined {
  // Copying to WASM costs more than sorting short series in JS.
  if (data.length < 252 || horizon > 21 ||
      (data.length < 1024 && (horizon === 1 || horizon > 10))) return undefined;
  if (data.length >= 2 ** 27 || !Reflect.get(globalThis, 'WebAssembly') || typeof atob !== 'function') {
    return undefined;
  }
  try {
    const row = packedHorizon(data, horizon, confidence);
    if (row.length !== 9) throw new Error('Unexpected Blood horizon layout');
    const [validWindows, skippedWindows, expectedShortfall, cutoffLoss, tailMass,
      tailCount, worstLoss, worstStart, worstEnd] = row;
    return { horizon, confidence, validWindows, skippedWindows, expectedShortfall,
      cutoffLoss, tailMass, tailCount, worstLoss, worstStart, worstEnd };
  } catch (error) {
    if (error instanceof Error) {
      if (error.name === 'CompileError' || error.name === 'LinkError') return undefined;
      if (error.name === 'InsufficientDataError') {
        throw new InsufficientDataError(1, 0, `complete windows of length ${horizon}`);
      }
      if (error.name === 'MetricsError') throw new MetricsError(error.message);
      if (error instanceof RangeError && /memory|allocation/i.test(error.message)) return undefined;
    }
    throw error;
  }
}

export function tryStress(
  base: Float64Array, stress: Float64Array, budget: number, confidence: number,
): [number, number] | undefined {
  if (base.length + stress.length < 256 || 2 * base.length + stress.length >= 2 ** 28 ||
      !Reflect.get(globalThis, 'WebAssembly') || typeof atob !== 'function') return undefined;
  try {
    return packedStress(base, stress, budget, confidence);
  } catch (error) {
    if (error instanceof Error && (error.name === 'CompileError' || error.name === 'LinkError')) return undefined;
    if (error instanceof RangeError && /memory|allocation/i.test(error.message)) return undefined;
    throw error;
  }
}
