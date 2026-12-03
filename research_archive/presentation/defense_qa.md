# Likely questions and suggested answers

**Did error-aware compression improve accuracy?**  
The primary injected comparison was 37/60 versus 36/60, a +1.7-point difference. At the problem level it had three wins, two losses, and 25 ties; the exploratory 95% interval was −10.0 to +13.3 points. We cannot claim an established benefit.

**Why report retention if accuracy did not improve?**  
Retention establishes that the manipulation worked: 30/30 injected error-aware summaries retained the rejected step versus 5/30 standard summaries. It also exposes a cost: 25/30 error-aware summaries displaced another original source span. Retention and utility are distinct outcomes.

**Does the problem-only result make the compression comparison invalid?**  
It limits the causal interpretation. Problem-only and full original reasoning each achieved 37/60 confirmed accuracy. The compression comparison remains a valid comparison of supplied contexts, but it does not show that those contexts were necessary for solving this cohort.

**Does strong problem-only performance prove benchmark contamination?**  
No. Familiarity, memorization, and independent mathematical reasoning are not separated by this experiment. Contamination is a possible confound, not an observed cause.

**Why are there so many unknown answers?**  
The deterministic evaluator conservatively abstains on unsupported notation or unextractable outputs. Unknown is included in confirmed-accuracy denominators and excluded from evaluable accuracy; it is never relabeled incorrect. Truncation is reported separately and may overlap other outcomes.

**Are two seeds 60 independent observations?**  
No. The 30 problems are independent units. We average the two seeds within each problem before paired differences and bootstrap resampling.

**Did the synthetic and context-pressure studies support the hypothesis?**  
The synthetic study hit a 600/600 ceiling. Context pressure was nearly saturated at 413/420, with every noncorrect outcome on one problem; the primary 128-token error-aware versus correction-only comparison tied. Neither establishes a broad benefit.

**Was standard compression deliberately prevented from retaining errors?**  
In the controlled injection study, no: standard used unrestricted relevance ranking. It retained injected error history in 5/30 cases. Error-aware used the same extraction mechanics with contextual error weighting.

**What did the injection change besides error history?**  
It added wording and length: mean checkpoints changed from 570.4 to 603.0 tokens. Therefore, an injection contrast is not attributable solely to the mathematical mistake.

**Is a lower completion-token count an efficiency win?**  
Only if total inference cost and uncertainty are considered. Full original reasoning averaged 471 fewer completion tokens than problem-only but 147 more total prompt-plus-completion tokens; both paired intervals included zero. Token counts also do not measure energy or VRAM directly.

**Can you claim error recurrence was reduced?**  
No. Heterogeneous injected errors lacked a reliable recurrence classifier. In context pressure, 359/420 classifications remained unknown after a conservative post-hoc audit. We report unknown rather than assuming avoidance.

**What would make a stronger next study?**  
First demonstrate that checkpoints materially improve a task relative to problem-only solving. Then freeze a compression policy and evaluate more independent problems with verified error histories, robust answer and recurrence grading, and explicit accounting for displaced progress.
