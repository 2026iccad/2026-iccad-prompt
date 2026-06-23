# Anonymized Artifact — ICCAD 2026 Submission

Anonymized supplementary materials for our ICCAD 2026 submission on RTL hardware-Trojan detection,
released for **double-blind review**. This repository provides a representative subset of the
**dataset**, the **prompts**, and **reference code**.

> Anonymized for review — no author or affiliation information is included.
> `(part)` marks subsets released for review; the full materials will accompany the camera-ready version.

## Contents

### `original dataset(part)/` — dataset subset
A representative subset of the hardware-Trojan benchmark. One folder per design; each
`<design>/src/` contains the RTL source (`*.v`) and a `labels.json` ground-truth file:

```json
{
  "design":   "RC5-AES-T100",
  "y_design": 1,            // 1 = Trojan-infected, 0 = clean
  "T_trig":   [""],         // trigger module(s)
  "T_pay":    ["TSC"]       // payload module(s)
}
```

Families included: AES, RC5-AES, RS232, RISC-V, PicoRV32, AXI bus IPs (Adapter / Crossbar / DMA),
and a Rocket-Chip SoC, together with Trojan-free (`*-TJfree`) baselines. TrustHub-derived designs
(AES / RS232 / RC5 / RISC-V) come from the public **TrustHub** benchmark suite — please cite TrustHub
when reusing them.

### `prompt/` — prompts
- `Stage I Prompt Structure.txt`
- `Stage III Prompt Structure.txt`

### `src(part)/graph rag/` — reference code
- `minimal_stage_II.py` — reference code for the bit-level DFG sub-graph retrieval.
