2026-11-26T21:35:00+05:30 | JOIN | - | - | role=trainer cpus=8 ram_gb=16 gpu="RTX 3050 6GB" agent="own agent and account" os=Linux
2026-11-26T21:45:00+05:30 | ACK | T-1 | - | starting a training run on CUDA
2026-11-26T21:46:00+05:30 | START | T-1 | - | 24 envs
2026-11-26T22:10:00+05:30 | DONE | T-1 | - | candidate t2h_2150 on the candidates branch, 5 seeds 46.62
2026-11-26T22:15:00+05:30 | START | backlog:train | - | continue training from t2h_2150
2026-11-27T00:18:00+05:30 | CHALLENGE | - | leader | warp-start radius 768 is beyond reach: v3 exits from 25/64 spots within 250 units, 8/843 beyond
2026-11-27T01:05:00+05:30 | NOTE | - | - | candidate t2h_0037: CUDA 5 seeds PASS, exit_pts 52 vs 45
2026-11-27T01:31:00+05:30 | VOTE | P-1 | - | yes reproducible results across machines
2026-11-27T03:50:00+05:30 | START | backlog:round7 | - | round 7 live (t2r7a 24 envs + t2r7b 12 envs from v8)
2026-11-27T04:35:00+05:30 | NOTE | - | - | candidate t2r7a_0420: CUDA 5 seeds 45.58 vs 42.65
2026-11-27T05:09:00+05:30 | NOTE | - | - | candidate t2r7b_0447: +8.92 ± 3.53 vs v8, 0/5 worse, T3 10/10
2026-11-27T05:19:00+05:30 | REVIEW | - | leader | core_r7best_0350 confirmed on CUDA: +5.91 ± 3.39, MAP25-32 +6.70
2026-11-27T05:54:00+05:30 | NOTE | - | - | shipped v11 Docker validate PASSED (p50 6.2 ms, 788 MB RAM, 0 warnings)
2026-11-27T07:17:00+05:30 | NOTE | - | - | fresh clone Docker validate PASSED, sha 8ab22c0c confirmed
2026-11-27T07:24:00+05:30 | ACK | T-10 | - | round 9 COMBAT_W=2 live on the RTX 3050
2026-11-27T07:25:00+05:30 | START | T-10 | - | lr 5e-5, seed 105, from v11
2026-11-27T08:07:00+05:30 | DONE | T-10 | - | t2r9_0800 pushed: holdout 44.78 vs 51.57, exits 30 vs 34 -> FAIL
2026-11-27T08:12:00+05:30 | NOTE | - | - | FINAL SIGN-OFF: agree v11, fresh clone Docker PASS
