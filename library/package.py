"""Assemble a platform wheel for the C ABI and a typed ESM package."""

import json, re, shutil, subprocess, sys, tempfile
from pathlib import Path

dist = Path("dist").resolve()
ops = json.loads((dist / "operations.json").read_text())


def name(s):
    return "varMetric" if s == "var" else re.sub("_([a-z])", lambda m: m[1].upper(), s)


def output(op):
    if op == 279:
        return "number[]"
    if op == 278:
        return "[-1|0|1,0|1|2|3]"
    if op == 277:
        return "[number,number]"
    if op == 276:
        return "[number,number,number,number,number,number,number,number,number]"
    if op == 260:
        return "number[]"
    if op == 258:
        return "number[][]"
    if op == 259:
        return "number[]"
    if op in (255, 256):
        return "number[][]"
    if op == 257:
        return "number[]"
    if 252 <= op <= 254:
        return "number[]"
    if op in (248, 249, 251):
        return "number[]"
    if op == 250:
        return "number[][]"
    if op == 246:
        return "number[]"
    if op == 247:
        return "number[][]"
    if 241 <= op <= 244:
        return "number[]"
    if op in (237, 238, 239):
        return "number[]"
    if op == 240:
        return "Record<string,number | Record<string,number>>"
    if op in (228, 229, 230):
        return "number[][]"
    if op in (231, 233, 235, 236):
        return "number[]"
    if op == 234:
        return "number | null"
    if op == 132:
        return "string | null"
    if op in [
        100,
        101,
        102,
        103,
        106,
        107,
        109,
        110,
        111,
        112,
        114,
        157,
        158,
        159,
        160,
        164,
        173,
        174,
        178,
        179,
        181,
        182,
        183,
        184,
        214,
        215,
    ]:
        return "number[][]"
    if (
        60 <= op <= 73
        or 90 <= op <= 99
        or 124 <= op <= 126
        or 135 <= op <= 139
        or 141 <= op <= 144
        or 150 <= op <= 163
        or 190 <= op <= 194
        or 200 <= op <= 204
        or 216 <= op <= 226
        or op in [81, 104, 108, 113, 172, 175, 177, 180, 185, 186, 187, 188, 207, 208]
    ):
        return "number[]"
    return "number"


types = """export type Input = number | ArrayLike<number | null> | readonly (readonly number[] | Float64Array)[]
export type Secondary = Input | readonly Date[]
export interface Options { param?: number; periods?: number; rate?: number }
export interface ReportOptions { periods?: number; rate?: number; confidence?: number }
export class EmptySeriesError extends Error {}
export class MetricsConfig { constructor(options?: Partial<MetricsConfig>); periodsPerYear:number; riskFreeRate:number; mar:number; ddof:number }
export interface PortfolioMetrics {annualizedReturn:number;volatility:number;sharpe:number;sortino:number;calmar:number;maxDrawdown:number;ulcerIndex:number}
export interface WalkForward {windows: Array<{trainStart:number;trainEnd:number;testStart:number;testEnd:number;weights:number[];trainMetrics:PortfolioMetrics;testMetrics:PortfolioMetrics}>;stitchedReturns:number[]; stitchedEquity:number[];oosMetrics:PortfolioMetrics;inSampleStitchedMetrics:PortfolioMetrics;overfitFlags:{sharpeDropRatio:number; isOverfitProne:boolean}}
export interface CalendarEvent {date: Date; label: string; symbol?: string | null; sourceUrl?: string; afterClose?: boolean}
export interface EventCalendar {events: readonly CalendarEvent[]}
export interface CalendarRange {start?: Date; end?: Date; snapshot?: EventCalendar}
export interface ResampleOptions {method?:"stationary"|"circular"|"iid";seed?:number|bigint;blockLength?:number}
export interface WindowOptions {train:number;test:number;step?:number;embargo?:number;mode?:"rolling"|"expanding"}
export interface NanuQuant {
  walkForwardWindows(n:number,options:WindowOptions):[number,number,number,number][]
  purgedKfold(n:number,k:number,options?:{embargo?:number}):[number[],number[]][]
  walkForwardDecay(x:number[],y:number[]):{meanDecay:number;medianDecay:number;pctNegative:number;slope:number;rSquared:number}
  oosAggregate(x:number[],returns?:number[],maxDd?:number[]):{sharpeP10:number;sharpeP50:number;sharpeP90:number;sharpeIqr:number;sharpeStripped:number;consistency:number;returnP10:number;returnP50:number;maxDdP90:number}
  monteCarlo(x:number[],options?:ResampleOptions & {nSims?:number;horizon?:number;periodsPerYear?:number;percentiles?:number[];returnPaths?:boolean}):{finalReturns:number[];maxDrawdowns:number[];maxDrawdownDurations:number[];returnToVol:number[];bands:Record<string,number[]>;paths:number[][]|null;blockLength:number}
  RESAMPLING_INTERNALS:{chunkElements:number}
  resampleIndices(streams:number,length:number,pool:number,method:string,block:number,seed:bigint,first?:number):Int32Array
  splitmix64(base:bigint,index:number|bigint):bigint
  toSeed(value:unknown):bigint
  Xoshiro128: new (seed:bigint)=>{readonly state:number[];next():number;nextInt(bound:number):number;nextDouble():number;shuffle<T>(items:T[]):void}
  ema(x:number[], period:number, options?:{seed?:"first"|"sma";adjust?:boolean}):number[]
  rsi(x:number[], period:number, options?:{seed?:"zero"|"first_change"|"sma";method?:"wilder"}):number[]
  packedReport(x: number[] | Float64Array):Float64Array | undefined
  batchMetrics(x: ArrayLike<number | null>,width?:number):Float64Array
  MetricsConfig:typeof MetricsConfig
  EmptySeriesError:typeof EmptySeriesError
  MetricsError:ErrorConstructor
  InsufficientDataError:new (...args:unknown[])=>Error
  BenchmarkMismatchError:new (...args:unknown[])=>Error
  getConfig(): MetricsConfig
  setConfig(config: Partial<MetricsConfig>):void
  resetConfig():void
  getAnnualizationFactor(periods?:number,freq?:"D"|"W"|"M"|"H"|"min"|"s"):number
  count(x:number[],predicate:(v:number)=>boolean):number
  filter(x:number[],predicate:(v:number)=>boolean):number[]
  isMissing(x?:number|null):boolean
  validateBenchmarkMatch(x:number[],y:number[]):void
  validateMinLength(x:number[],n:number,metric?:string):void
  matCreate(rows:number,cols:number,fill?:number):number[][]
  runWalkForward(x:number[][],allocator:(ctx:{trainReturns:number[][];legIndices:number[]})=>number[],opts:{trainDays:number;testDays:number;stepDays?:number;minTrainDays?:number;periodsPerYear?:number}):WalkForward
  monthlyReturnsMatrix(x:Input,dates:Secondary,opts?:{compounded?:boolean}):{years:number[];months:number[];data:Map<string,number>}
  optimizeWeights(objective:(weights:number[])=>number,n:number,constraints?:{minWeight?:number;maxWeight?:number},config?:{maxIterations?:number;tolerance?:number;initialStep?:number;restarts?:number;seed?:number}):{weights:number[];objectiveValue:number;converged:boolean;iterations:number;nanCount:number}
  fomcCalendar(options?: CalendarRange): EventCalendar
  earningsCalendar(options?: CalendarRange & {symbols?: string | string[]}): EventCalendar
  fetchEventCalendar(options?: {url?: string}): Promise<EventCalendar>
  distribution(x: Input, dates?: Secondary, options?: {compounded?: boolean}): Record<string, Record<string,number | number[]>>
  compute(name: string, x: Input, y?: Secondary, options?: Options): number | number[] | number[][] | string | null | Record<string,number | Record<string,number>>
  fullMetrics(x: Input, benchmark?: Input, options?: ReportOptions): Record<string, Record<string, number> | null>
  metricsSummary(x: Input, benchmark?: Input, options?: ReportOptions): Record<string, number>
"""
for k, v in json.loads((dist / "constants.json").read_text()).items():
    types += f"  readonly {k}: {json.dumps(v)}\n"
for k, (op, *_) in ops.items():
    if op == 279:
        types += "  moveDrawdowns(x: Input, options: {moveIndex:number; maxCandidates:number}): number[]\n"
        continue
    if op == 278:
        types += f"  sharpeRelation(x: Input, options?: {{threshold?:number}}): {output(op)}\n"
    if op == 277:
        types += "  stressInterval(x: Input, y: Input, options?: {lossBudget?:number; confidence?:number}): [number,number]\n"
    if op == 276:
        types += f"  horizonRisk(x: Input, options?: {{ horizon?: number; confidence?: number }}): {output(op)}\n"
    if op in (95, 151, 152, 153, 154, 155, 156):
        optional = "?" if op == 153 else ""
        types += f"  {name(k)}(x:number[],period{optional}:number,options?:{{percent?:boolean;annualize?:boolean;periodsPerYear?:number}}):number[]\n"
    types += f"  {name(k)}(x: Input, y?: Secondary, options?: Options): {output(op)}\n"
types += "}\nexport function createNanuQuant(bytes: BufferSource | WebAssembly.Module): NanuQuant\n"
(dist / "index.d.mts").write_text(types)
(dist / "node.d.mts").write_text(
    "import type { NanuQuant } from './index.mjs'\ndeclare const nq: NanuQuant\nexport default nq\n"
)
# Derive the ESM named exports from the actual initialized instance.
# Always start from the source so repacking the same binary is idempotent.
node = dist / "node.mjs"
node.write_text(Path("bindings/node.mjs").read_text())
api_keys = json.loads(
    subprocess.check_output(
        [
            "node",
            "--input-type=module",
            "-e",
            "import nq from './node.mjs';console.log(JSON.stringify(Object.keys(nq)))",
        ],
        cwd=dist,
    )
)
with node.open("a") as js, (dist / "node.d.mts").open("a") as declarations:
    for key in sorted(api_keys):
        js.write(f"export const {key}=nq.{key}\n")
        declarations.write(f'export const {key}: NanuQuant["{key}"]\n')
subprocess.run(["npm", "pack", "--silent"], cwd=dist, check=True)
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    pkg = root / "nanuquant_blood"
    pkg.mkdir()
    shutil.copytree(
        dist / "_blood_bridge",
        pkg / "_blood_bridge",
        ignore=shutil.ignore_patterns("__pycache__", "*.so"),
    )
    shutil.copy(dist / "nanuquant_blood.py", pkg / "__init__.py")
    with (pkg / "__init__.py").open("a") as init:
        init.write(
            "\nfrom ._modules import register as _register\n_register(__name__)\n"
        )
    for name in [
        "_trades.py",
        "_exact.py",
        "_simulation.py",
        "_institutional.py",
        "_modules.py",
        "_rng.py",
        "event_calendars.py",
        "event_calendars.json",
    ]:
        shutil.copy(dist / name, pkg)
    for f in [
        "libnanuquant.so",
        "nanuquant.h",
        "polars-profile.json",
        "operations.json",
        "report.json",
        "NOTICE",
        *map(lambda p: p.name, dist.glob("LICENSE*")),
    ]:
        shutil.copy(dist / f, pkg)
    (root / "pyproject.toml").write_text("""[build-system]
requires = ["setuptools==80.9.0","wheel==0.45.1","numpy>=2.0,<3"]
build-backend = "setuptools.build_meta"
""")
    (root / "setup.py").write_text("""from setuptools import Extension, setup
from setuptools.command.bdist_wheel import bdist_wheel
import numpy as np
import platform
import sys

class NativeWheel(bdist_wheel):
    def get_tag(self):
        python, abi, target = super().get_tag()
        # A universal CPython can compile a dual-architecture adapter while
        # the Blood library still only implements the host architecture.
        if sys.platform == "darwin":
            target = target.replace("universal2", platform.machine())
        return python, abi, target

setup(cmdclass={"bdist_wheel": NativeWheel}, name='nanuquant-blood', version='0.1.0', python_requires='>=3.9',
    install_requires=['polars>=1.21.0','numpy>=1.24'], packages=['nanuquant_blood', 'nanuquant_blood._blood_bridge'], package_data={'nanuquant_blood._blood_bridge':['LICENSE', 'adapter.json'],'nanuquant_blood':['*.so','*.h','*.json','NOTICE','LICENSE*']},
    ext_modules=[Extension("nanuquant_blood._blood_bridge._accelerated",
        ["nanuquant_blood/_blood_bridge/_accelerated.c"],
        include_dirs=[np.get_include()], libraries=['dl'] if sys.platform=='linux' else [])])
""")
    subprocess.run(
        ["uv", "build", "--python", sys.executable, "--wheel", "--out-dir", str(dist), "--quiet"],
        cwd=tmp,
        check=True,
    )
