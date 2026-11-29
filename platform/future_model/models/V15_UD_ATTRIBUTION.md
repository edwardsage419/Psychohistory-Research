# v0.15 UD Chinese GSD attribution

The word/POS lattice, character sequence and dependency weights adapt [UD Chinese GSD v2.17](https://github.com/UniversalDependencies/UD_Chinese-GSD/tree/e0d85a020182e264d6384be2a59c0f4879a1cc35), credited to Google and Mo Shen, Ryan McDonald, Dan Zeman, and Peng Qi. The model is distributed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

The artifacts contain aggregate scores, a vocabulary derived from public annotated token forms, and character features derived from the same public source. It contains zero original sentences, documents, account data, and private dialogue records. Input files and attribution are pinned in the [training receipt](../reports/v15_ud.json). The [reproducer](../scripts/train_v15_ud.py) verifies every source hash, fits the parameters from scratch and compares three lattice configurations on the public development split. This artifact is for offline syntax research.

The [character model reproducer](../scripts/compare_v15_ud_characters.py) fits the additional structured perceptron and replays the exported artifact with standard-library inference.
