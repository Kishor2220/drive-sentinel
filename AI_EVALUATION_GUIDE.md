# Local evaluation worksheet

Create a UTF-8 CSV outside the checkout in a private examiner directory. Use independent examiner ground truth from the stationary test plan. Record one final outcome per trial and module. Use anonymous trial codes, a reproducible condition label, and elapsed milliseconds from stimulus to first qualifying response where measured. Leave latency empty for a non-response.

```csv
trial,condition,module,truth,result,latency_ms
```

| Module | Ground truth | Conclusive observations |
|---|---|---|
| identity | genuine, impostor | matched, mismatch |
| pad | attack, bona_fide | live, suspected_spoof |
| liveness | attempt | completed, failed |
| substitution | changed | detected, missed |
| intervention | present, absent | alert, clear |

All modules allow uncertain and unavailable. For intervention, annotate physical ground truth independently of the system's hand-zone alert. Record print, screen photo and video separately in the condition field. Repeat genuine and impostor comparisons across lighting, camera positions and consenting participants. Keep real and synthetic trial files separate.

```powershell
.\.venv\Scripts\python.exe -m tools.evaluate D:\ExaminerArchive\trials.csv
```

The output gives overall and per-condition counts, denominators and 95% Wilson intervals. Identity false acceptance counts impostors reported matched. False rejection counts genuine trials explicitly reported mismatch. Genuine success counts genuine matches. PAD APCER counts attack presentations reported live. BPCER counts bona fide presentations reported suspected spoof. These trial-level rates include undecided trials in the corresponding truth denominator. Inspect uncertain and unavailable rates alongside each result. Liveness and substitution rates use attempted and changed trials respectively. Intervention precision uses alerts as its denominator and recall uses actual interventions. Latency is the median of supplied measurements and includes its sample count. A missing denominator gives null. Repeated trials on the same participant may be correlated, so the simple binomial intervals do not account for participant clustering.

Synthetic unit fixtures test the arithmetic. Physical accuracy measurements are pending.
