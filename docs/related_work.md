# Related work

## NEON (Jeong, Won, Park, Hong; arXiv 2612.03894, 2 Dec 2026)

"NEON: Procedural Error Detection as Requirement Verification against Normal Executions". Our copy:
`docs/paper/neon_2612.03894.pdf` (main paper only: 8 pages + references). The supplementary material, which the
paper cites for the requirement generator, the question format, the role schema details and the task-graph repair,
is **not** in our copy.

Tags: **[paper]** = stated in the paper (section given). **[ours]** = my inference or our project's view, not
stated in the paper.

### What NEON does

- **Problem.** [paper, §1, §3.1] Frame-level procedural error detection, learned from error-free ("normal")
  videos only. No error example is used for training or for the threshold. Test videos come without step
  boundaries.
- **Requirement.** [paper, §3.1] "A condition that the procedure imposes on a correct execution, such as the
  order of two steps or the tool of a step." Two principles: observe a requirement where its violation would leave
  evidence, and judge the observation against the same observation in normal videos.
- **Locating.** [paper, §3.2] A temporal action segmentation network trained on normal videos, plus dynamic-
  programming alignment to the task graph (from GTG2Vid). The alignment only locates steps; it is not itself taken
  as the error decision. 24% (EgoPER) and 29% (CaptainCook4D) of normal frames are unassigned, so being unassigned
  is not an error by itself.
- **Sequence level.** [paper, §3.2] Order: realign with the constraints on one step relaxed; the cost drop is
  ranked against normal videos. Inserted actions: unassigned frames that look like a step not permitted there,
  ranked against normal unassigned frames. Skipped steps are handled in the supplement.
- **Execution level.** [paper, §3.3] For each step, "a frozen language model reads the instruction and lists the
  requirements that a correct execution must satisfy, each as a pair of a semantic role and a value, such as
  (Instrument, spoon) or (Destination, kettle)". Roles come from a fixed schema adapted from PIE-V (Loginova &
  Keller, CVPRW 2026). Roles visible in the figures: Action, Object, Instrument, Manner, Destination, Invariant
  (e.g. "(Invariant, stays contained)" for drizzling honey). Each pair becomes a yes/no question from a fixed
  template, "Is the <role> in this step '<value>'?". A frozen VLM answers from 8 or 16 frames; the answer is
  log-odds of yes vs no at the first token, standardized by the median and spread of the normal answers to the same
  question, and ranked among the standardized normal answers. Step duration is ranked the same way.
- **Combination.** [paper, §3.4] Minimum rank with a Šidák correction, then ranked once more against normal
  frames; alarm at α = 0.05. Each alarm traces back to one rank, so a requirement alarm reports its role-value pair
  as the explanation.
- **Results.** [paper, §4] Best frame AUC on EgoPER (82.8 vs 73.8), CaptainCook4D (65.1 vs 62.5; the 95%
  interval of the gain over AEM includes zero), HoloAssist, EgoOops, with Qwen3-VL-8B as the VLM. Replacing the
  normal-video comparison by a fixed cut on the VLM answer costs 4.3 AUC on EgoPER. Without any video, Qwen3-VL-8B
  already gives the normal answer to 91.1% of EgoPER questions. On CaptainCook4D the choice of VLM barely matters
  (63.9 to 65.7), because "many errors of CaptainCook4D concern measurement, timing, or temperature, which a short
  clip does not show regardless of the model" (§4.5). The conclusion names errors of degree (quantity, heating
  time) as the main open problem.
- **Pinwheels example.** [paper, Fig. 3] The qualitative example is an *EgoPER* Pinwheels video (not
  CaptainCook4D): an inserted action (sugar poured on the tortilla) and modifications/slips such as folding instead
  of rolling and cleaning the spoon instead of the knife, caught by "(Action, roll)" and "(Object, knife)".

### Where it overlaps with our framework

- **Both split a task into conditions that every correct execution meets.** NEON's requirement and our essential
  subgoal (`docs/subgoal_framework.md`) are close in definition. [paper §3.1; ours]
- **Both treat normal recordings as the reference for "met".** NEON assumes every requirement is met in normal
  videos and uses their answers as the answer key [paper §3.3]. Our necessity check uses the same assumption, and
  our round-2 rule "variation seen in good recordings doesn't fail a subgoal" is the same idea applied to the
  wording. [ours]
- **Both generate the conditions with a frozen language model from the instruction text** (in our plan, see
  `docs/subgoal_prediction_plan.md`). [paper §3.3; ours]
- **Same VLM, same dataset.** Qwen3-VL-8B and CaptainCook4D in both. [paper §4.1; ours]
- **Same warnings we found.** The VLM's yes-bias and answers without video (our text-only baseline and the level-3
  "everything is a mistake" result) [paper §3.3, §4.4]; timing / temperature / amount errors not visible in a clip
  (our `not_seen`) [paper §4.5, §5]; a per-condition explanation of each alarm (our WHAT line and right-reason
  rate) [paper §3.4, §4.2].

### Where it differs

| | NEON | Our framework |
|---|---|---|
| What counts as an error | Deviation from the instruction; scored against the dataset's error labels [paper §4.1] | An essential subgoal not met; a different way that still meets every subgoal is a variation, even if the dataset tags it [ours] |
| How conditions are worded | Role-value pairs taken from each instruction, e.g. (Instrument, spoon) [paper §3.3] | By function, no recipe measurements, no named tool unless only that tool works, with a `good_enough` line [ours] |
| Unit | Every step gets requirements [paper §3.3] | A subgoal belongs to a step or to the end of the video; some steps have none [ours] |
| Implicit goals | Not discussed; requirements come from the instruction text only [paper §3.3]. Whether the PIE-V schema has roles for hygiene or safety is in the supplement we don't have. | Hygiene and safety ("safe to eat") are explicit parts of the goal, including hands and mouths [ours] |
| Decision | Rank among normal answers, threshold from normal videos, no "uncertain" [paper §3.3–3.4] | met / not_met / uncertain (borderline, resolution), resolved from the outcome later in the recording [ours] |
| What is evaluated | A detector: frame-level AUC, segment F1 [paper §4] | The list itself (necessity, coverage of bad dishes, agreement with a reviewed list); detection comes later [ours] |
| Order, insertions, omissions | Handled by alignment and unassigned-frame ranks [paper §3.2] | Kept out of the single-clip setting; per-video questions [ours] |
| Normal videos needed | Trains the segmentation network; AUC saturates at about 5 normals per recipe on CaptainCook4D [paper §4.5] | 4–6 normals per recipe, used only to check the list [ours] |

Inferences that follow from these differences [ours, not tested]:

- NEON's requirements should flag harmless deviations by design. If the instruction says "butter knife" and the
  person uses a spoon that spreads just as well, (Instrument, butter knife) fails. This is right for NEON's
  objective (match the dataset tags), and it is the main thing our comparison (d) in the plan measures.
- NEON's requirements should miss implicit failures that no instruction names, such as licking a knife and putting
  it back into a shared jar, unless the role schema has an invariant for it.
- NEON's "rank against normal answers" could be reused later to judge our subgoals with a VLM; it addresses the
  yes-bias we see with fixed cuts. That is a detection question, separate from the list-prediction work planned now.
- Because the requirement generator, its prompt and the full role schema are in the supplement, our NEON-style
  baseline is an approximation built from §3.3 and the figures, not a reproduction.

### Other work the paper points to (not read yet)

- PIE-V, Loginova & Keller, CVPRW 2026: the semantic-role schema NEON adapts.
- Mistake attribution (Li, Jain, Bellos, Corso, CVPR 2026): attributes errors to violated semantic roles.
- AXG-Reasoner (Lee & Elhamifar): subaction graph from normal videos, frozen-VLM correctness scores cut at 0.5.
- ZeProM (Ozsoy et al., arXiv 2606.21579): zero-shot VLM segmentation and error labeling in one call.
- Review: Bacharidis & Argyros, CVIU 2026, vision-based mistake analysis in procedural activities.
- **ProVIA** (Wen, Yang, Weissert, Scherrer, Zöllner, Liu, Chen, Wei, Zheng, Peng, 2026), "ProVIA: Procedure state
  tracking for online mistake detection in egocentric videos". NEON ref. [39]; NEON's only mention is in its
  structure-based related work, among online methods that check recognized steps against "procedure states"
  [paper, §2]. To read: it tracks state online, which is close to our offline vs online note in
  `docs/subgoal_framework.md` (ask now or wait and see) and to subgoals that must hold when a step ends [ours].
  Venue and link not yet found.
