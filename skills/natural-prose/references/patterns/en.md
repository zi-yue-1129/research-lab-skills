# English pattern pack (`en`)

What `en.json` matches, why each category reads as machine-written, and how
to fix it. **Tells** are rewritten. **Checks** are tested against the
evidence first: the word may be right. All examples are invented.

Exception for every category: a term that is standard in the field stays
("robust estimator" in statistics, "landscape" in ecology, "paradigm shift" in
philosophy of science, "significant" next to a reported test).

## Tells

### stock-vocabulary
Words that turn up far more in generated text than in papers: *delve,
tapestry, testament to, intricate, pivotal, showcase, underscore, realm,
seamless, foster, embark, multifaceted, cornerstone, synergy, groundbreaking,
cutting-edge, meticulous, holistic, harness the power of*.

> **Before:** We delve into the intricate interplay between noise and
> calibration, showcasing a seamless integration of both.
> **After:** We measure how label noise changes calibration error
> (Section 4).

### significance-hype
Importance asserted rather than shown: *paves the way, a crucial step
toward, plays a pivotal role, sheds light on, bridges the gap, opens new
avenues, of paramount importance, far-reaching implications*.

> **Before:** This work paves the way for a new generation of robust models.
> **After:** The encoder keeps accuracy within 2 points under 20% label noise,
> where the baseline loses 9 (Table 4).

### formulaic-opener
Scene-setting that could open any paper: *In recent years…, With the rapid
development of…, Despite recent advances…, has attracted increasing
attention*.

> **Before:** In recent years, tabular deep learning has attracted increasing
> attention.
> **After:** Most tabular models discard the type of each feature and must
> relearn it from data.

### boilerplate-emphasis
Sentences that announce importance: *It is worth noting that, It should be
emphasized that, It is clear that, Needless to say*. Delete the announcement.

> **Before:** It is worth noting that the gain holds across all datasets.
> **After:** The gain holds on all three datasets (Table 2).

### filler-phrase
Long forms of short ones: *in order to* → *to*; *due to the fact that* →
*because*; *serves as a* → *is a*; *a wide range of* → the count.

### negative-parallelism
*Not just X, but Y*; *It is not about X, it is about Y*. Once in a paper can
work. As a habit it is a tell. State Y.

### ing-tail
A participle clause tacked on to give a verdict: *…, highlighting its
potential*; *…, underscoring the need for*. Cut it, or make it a sentence that
carries its evidence.

### stock-conclusion
*In conclusion, In summary, Future research is needed to…, This study
highlights…*. End on the specific result or the specific open problem.

> **Before:** Future research is needed to further explore this topic.
> **After:** Whether the effect holds for streams with delayed labels is
> open; our datasets all have immediate labels.

### connective-run (structure)
Consecutive sentences opening with *Moreover, Furthermore, Additionally,
Notably, Importantly*. Keep a connective where it marks a real logical turn
(*However, Therefore, In contrast*); let the rest go.

> **Before:** Moreover, the method is fast. Furthermore, it is simple.
> Additionally, it scales.
> **After:** The method is fast and simple, and it scales to one million rows
> (Section 5).

## Checks

### overclaiming-verb
*prove, establish that, confirm that, guarantee, clearly shows, solves the
problem*. Fine for a theorem or a confirmatory test; otherwise use the verb
table in `SKILL.md`.

### significance-without-test
*significant(ly), substantial(ly), dramatic(ally), remarkable, marked(ly)* in
a sentence with no number, test, or table pointer.

> **Before:** Our method significantly outperforms prior approaches.
> **After:** Our method improves accuracy by 4 to 7 points over the strongest
> prior approach (Table 3; paired t-test, p < 0.01).

### empty-intensifier
*extensive experiments, comprehensive evaluation, numerous, various, a vast
number of*. Replace with the count and names.

> **Before:** We conduct extensive experiments on a wide range of datasets.
> **After:** We evaluate on three datasets: ImageNet, CIFAR-100, and
> iNaturalist.

### novelty-claim
*novel, to the best of our knowledge, for the first time, unprecedented*.
One "novel" per paper is plenty. Say what differs from the closest prior work.

### vague-hedge
*somewhat, relatively, fairly, to some extent, quite, arguably*. Quantify, or
use a hedge that names the uncertainty.

### citation-dump
Four or more citations in one bracket. Cite the one or two that matter and
say what each did.

> **Before:** Many methods exist [3, 7, 9, 12, 15].
> **After:** The closest method, TabNet [7], encodes all features jointly; we
> condition on each feature's type instead.

### contribution-cliche
*Our contributions are threefold…* followed by "a novel method, extensive
experiments, strong results". Keep the list if the venue expects one, and make
each item name its result.

## Structure (all packs)

- **long-sentence**: over 38 words. Split where a second idea starts.
- **uniform-rhythm**: five sentences in a row within ±25% of the same length.
- **uniform-paragraphs**: four or more paragraphs with almost the same length.
- **enumeration-scaffold**: *First… Second… Finally* holding together points
  that are not a sequence.
- **list-heavy / bold-lead-ins**: an argument chopped into bullets, or
  paragraphs that open with a bold label and a colon.
- **dash**: more than two em dashes in the document. Use commas, a colon,
  parentheses, or two sentences.
