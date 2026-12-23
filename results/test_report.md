runs: 144; scenarios: 12

### ALL
| mode | field violation rate | session success | scenario success | tokens/scenario (total) | of which pipeline | retrieval precision | stale/wrong retrieved | active facts stored |
|---|---|---|---|---|---|---|---|---|
| no_memory | 64.2% (63.0%-65.3%) | 0.0% | 0.0% | 31,123 (30,958-31,301) | 0 | n/a | n/a | 0.0 |
| full_context | 1.0% (0.0%-1.7%) | 95.0% (91.7%-100.0%) | 91.7% (83.3%-100.0%) | 77,843 (74,547-81,114) | 0 | n/a | n/a | - |
| naive_memory | 6.8% (6.7%-7.0%) | 68.9% (68.3%-70.0%) | 52.8% (41.7%-58.3%) | 56,177 (55,673-56,712) | 11,219 (11,122-11,319) | 78% | 14% | 149.3 (143.8-154.0) |
| pipeline_memory | 1.7% (0.7%-2.7%) | 91.7% (86.7%-96.7%) | 83.3% | 55,201 (54,990-55,562) | 19,152 (19,131-19,184) | 96% | 3% | 5.3 (5.2-5.3) |

### stable
| mode | field violation rate | session success | scenario success | tokens/scenario (total) | of which pipeline | retrieval precision | stale/wrong retrieved | active facts stored |
|---|---|---|---|---|---|---|---|---|
| no_memory | 66.7% (65.0%-68.0%) | 0.0% | 0.0% | 31,222 (31,130-31,280) | 0 | n/a | n/a | 0.0 |
| full_context | 0.0% | 100.0% | 100.0% | 69,024 (67,907-70,856) | 0 | n/a | n/a | - |
| naive_memory | 0.7% (0.0%-2.0%) | 96.7% (90.0%-100.0%) | 91.7% (75.0%-100.0%) | 51,495 (51,308-51,680) | 10,530 (10,340-10,857) | 88% | 0% | 147.4 (139.0-161.0) |
| pipeline_memory | 0.0% | 100.0% | 100.0% | 52,760 (52,568-53,048) | 18,637 (18,537-18,738) | 100% | 0% | 5.1 (5.0-5.2) |

### change
| mode | field violation rate | session success | scenario success | tokens/scenario (total) | of which pipeline | retrieval precision | stale/wrong retrieved | active facts stored |
|---|---|---|---|---|---|---|---|---|
| no_memory | 67.0% | 0.0% | 0.0% | 31,216 (30,831-31,566) | 0 | n/a | n/a | 0.0 |
| full_context | 1.3% (0.0%-4.0%) | 93.3% (80.0%-100.0%) | 83.3% (50.0%-100.0%) | 82,161 (78,284-87,709) | 0 | n/a | n/a | - |
| naive_memory | 12.7% (11.0%-15.0%) | 45.0% (35.0%-50.0%) | 25.0% | 59,743 (57,521-61,230) | 11,962 (11,542-12,439) | 71% | 20% | 156.3 (149.5-163.5) |
| pipeline_memory | 1.7% (1.0%-3.0%) | 91.7% (85.0%-95.0%) | 75.0% | 57,619 (56,812-58,880) | 19,611 (19,538-19,694) | 94% | 4% | 5.3 (5.0-6.0) |

### change_noise
| mode | field violation rate | session success | scenario success | tokens/scenario (total) | of which pipeline | retrieval precision | stale/wrong retrieved | active facts stored |
|---|---|---|---|---|---|---|---|---|
| no_memory | 59.0% (57.0%-61.0%) | 0.0% | 0.0% | 30,931 (30,798-31,081) | 0 | n/a | n/a | 0.0 |
| full_context | 1.7% (0.0%-5.0%) | 91.7% (75.0%-100.0%) | 91.7% (75.0%-100.0%) | 82,344 (77,450-84,805) | 0 | n/a | n/a | - |
| naive_memory | 7.0% (6.0%-8.0%) | 65.0% (60.0%-70.0%) | 41.7% (25.0%-50.0%) | 57,294 (56,284-58,190) | 11,166 (10,889-11,432) | 75% | 21% | 144.2 (139.5-148.0) |
| pipeline_memory | 3.3% (1.0%-5.0%) | 83.3% (75.0%-95.0%) | 75.0% | 55,224 (54,757-55,772) | 19,207 (18,988-19,412) | 93% | 5% | 5.5 (5.0-5.8) |

### conflict handling (change scenarios: new value active AND old value gone)
- naive_memory: 0% of 24 change-runs
- pipeline_memory: 96% of 24 change-runs

### store hygiene at end (avg per scenario)
- naive_memory: active=149.3 (current=73.1, stale=15.3, wrong=3.4, junk=57.4); total incl. superseded=149.3
- pipeline_memory: active=5.3 (current=5.2, stale=0.0, wrong=0.0, junk=0.1); total incl. superseded=5.9

### cumulative tokens (agent + pipeline) through session k, mean per scenario
| mode | s1 | s2 | s3 | s4 | s5 | s6 |
|---|---|---|---|---|---|---|
| no_memory | 5,180 | 10,403 | 15,649 | 20,807 | 25,928 | 31,123 |
| full_context | 5,341 | 14,033 | 25,063 | 39,473 | 56,874 | 77,843 |
| naive_memory | 7,750 | 18,008 | 27,739 | 37,160 | 46,944 | 56,177 |
| pipeline_memory | 8,251 | 18,262 | 27,557 | 36,825 | 45,972 | 55,201 |

### memory-agent calls: avg memory searches per session (sessions>=2)
- naive_memory: 1.0 search calls/session
- pipeline_memory: 1.0 search calls/session
