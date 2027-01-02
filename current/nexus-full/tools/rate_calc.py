#!/usr/bin/env python3
"""限额派发计算器：按厂商 RPM/TPM 算每分钟派发路数与推荐并发。
用法（示例数字，非任何具体厂商限额）: python3 rate_calc.py --rpm 25 --tpm 250000 --avg-tokens 8000 --avg-seconds 60 [--safety 0.8] [--vendor-cap 2]
"""
import argparse, math, sys

def main():
    p = argparse.ArgumentParser(description="限额派发计算器")
    p.add_argument("--rpm", type=float, required=True, help="每分钟请求上限")
    p.add_argument("--tpm", type=float, required=True, help="每分钟 token 上限")
    p.add_argument("--avg-tokens", type=float, required=True, help="单路任务平均总 token（含推理）")
    p.add_argument("--avg-seconds", type=float, required=True, help="单路任务平均耗时秒")
    p.add_argument("--safety", type=float, default=0.8, help="安全余量系数，默认 0.8")
    p.add_argument("--calls-per-task", type=float, default=1, help="单路任务平均 API 调用次数（工具循环多步时 >1）")
    p.add_argument("--vendor-cap", type=int, default=0, help="主人定的该厂商并发上限，0=不限")
    a = p.parse_args()
    if min(a.rpm, a.tpm, a.avg_tokens, a.avg_seconds) <= 0 or not (0 < a.safety <= 1):
        print("error: 参数必须为正，safety 在 (0,1]", file=sys.stderr); return 2
    rpm = a.rpm * a.safety; tpm = a.tpm * a.safety
    by_rpm = rpm / a.calls_per_task
    by_tpm = tpm / a.avg_tokens
    dispatch = min(by_rpm, by_tpm)
    concurrency = dispatch * a.avg_seconds / 60
    rec = max(1, math.floor(concurrency))
    if a.vendor_cap:
        rec = min(rec, a.vendor_cap)
    bottleneck = "RPM" if by_rpm <= by_tpm else "TPM"
    print(f"可用限额（×{a.safety}余量）: {rpm:.1f} RPM / {tpm:.0f} TPM")
    print(f"每分钟最多新派: 按RPM {by_rpm:.1f} 路，按TPM {by_tpm:.1f} 路，取最小 {dispatch:.1f} 路（瓶颈 {bottleneck}）")
    print(f"稳态并发（Little定律）: {concurrency:.1f} 路；推荐并发: {rec} 路" + (f"（受厂商上限 {a.vendor_cap} 约束）" if a.vendor_cap and rec == a.vendor_cap else ""))
    print("派活规则: 令牌桶按可用限额放行，超限排队不硬冲；撞 429 指数退避并降并发一档。")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
