# Worked example

An invented paragraph pair, one per pack, run through the full process. The
point to notice: most of the fix is cutting and anchoring, and where the draft
had no evidence, the rewrite asks the author instead of inventing it.

## Chinese (`zh`)

**Before**

> 隨著深度學習的快速發展，表格資料建模受到了越來越多的關注。此外，該問題在醫療領域扮演著重要的角色。值得注意的是，現有方法大多依賴經驗調參。
>
> 本研究對特徵類型進行了深入分析，並在大量實驗中證明了所提方法的有效性，準確率顯著提升。實驗結果顯示，準確率提升4.2%（表3）。
>
> 綜上所述，本研究不僅提出了新的框架，更為後續研究提供了新的思路，具有重要的理論意義。

**Audit** (`prose_audit.py draft.md`): 9 tells, 4 checks.
formulaic-opener ×2, significance-hype ×3, boilerplate-emphasis,
connective-run, negative-parallelism, stock-conclusion; checks on 進行分析,
證明了, 顯著 (no test in that sentence), 大量實驗.

**Questions for the author** (step 2)

1. 醫療資料上，忽略欄位型態具體造成什麼問題？有沒有一個例子？
2. 「大量實驗」是幾個資料集、哪些？
3. 4.2% 是相對哪個基準方法？有做顯著性檢定嗎？
4. 這個方法還沒處理什麼情況？

**After** (author has not answered yet, so the gaps stay visible)

> 多數表格模型忽略每個欄位的資料型態，只能從資料中重新學習【待補：醫療資料上的具體例子】。現有方法多半靠經驗調參。
>
> 本研究比較三類欄位型態對模型的影響【待補：資料集數量與名稱】。所提方法的準確率比【待補：基準方法】高 4.2%（表3）。
>
> 本研究提出以欄位型態為條件的編碼器【待補：尚未處理的情況，例如標註延遲】。

**Gate:** `prose_audit.py --compare before.md after.md` → PASS (4.2%, 表3
kept). Re-audit: 0 tells. "顯著" was removed rather than kept, because no test
was reported; if the author supplies one, it can come back with its p-value.

## English (`en`)

**Before**

> In recent years, tabular deep learning has attracted increasing attention.
> Moreover, it plays a crucial role in many applications. It is worth noting
> that our method significantly outperforms prior approaches, highlighting its
> potential. We conduct extensive experiments on a wide range of datasets
> [3, 7, 9, 12, 15]. Accuracy improves by 4.2% over TabNet (Table 3), which is
> significant at p < 0.01 \cite{arik2021}.

**Audit:** 6 tells (formulaic-opener ×2, significance-hype,
boilerplate-emphasis, ing-tail, filler-phrase) and 3 checks: "significantly"
with no test in that sentence, "extensive experiments", and the
five-citation bracket. Re-audit of the revision: 0 tells, 1 check (the
bracket, below). Gate: PASS.

**After**

> Most tabular models discard each feature's type and must relearn it from
> data [TODO: concrete failure case]. On [TODO: number and names] datasets
> [3, 7, 9, 12, 15], our method improves accuracy by 4.2% over TabNet
> (Table 3), significant at p < 0.01 \cite{arik2021}.

The citation bracket is kept, because the gate counts each key; the change
log notes it as a check for the author ("which one or two of these matter,
and why?"). Dropping keys is the author's call, not the rewrite's.
