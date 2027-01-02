You want a model to recognize recyclable items, but you do not have millions of labeled photos. An existing image model looks promising—until you must decide how much of its previous training to keep.

Transfer learning means reusing what a model learned on another task. The practical question is whether those learned patterns suit your images, and how much evidence you have to justify changing them.

## One task, three starting points

**Hypothetical example:** suppose you have 600 labeled photos: 200 each of bottles, cans, and cardboard. Your goal is to classify an image into one of those three categories.

A pretrained model has already learned patterns from another image collection. Its **backbone**, the part that extracts useful image features, can feed a new **classification head**, the part that predicts your categories.

**Freeze:** keep the backbone unchanged and train only the new head. This is a useful first baseline when labeled data is scarce and the original images resemble yours; however, existing features may miss important differences.

**Fine-tune:** update some pretrained weights using your photos. This can adapt features to your task, but it also creates more opportunities for **overfitting**—learning training-specific details that do not generalize.

**Start fresh:** initialize the model without pretrained weights and train everything. Consider this when suitable pretrained models are unavailable or their assumptions are incompatible with your task; it usually demands more data and training resources.

## Run a small, controlled comparison

Assume the hypothetical collection can be separated without placing duplicates or photos of the same physical item across groups. For each category, reserve 140 images for training, 30 for validation, and 30 for testing: 420, 90, and 90 images respectively.

Training images update weights. Validation images guide choices, while test images remain untouched until those choices are final; any learned preprocessing must use training data only.

Use the same backbone architecture, image size, and splits for all three approaches. Allow each approach ten **epochs**, meaning ten passes through the training set.

For freezing, train the head for all ten epochs. For fine-tuning, train only the head for three epochs, then update the head and the backbone's upper layers for seven; for starting fresh, train the whole randomly initialized model for ten.

Select each run's checkpoint using validation performance. Record training time and validation accuracy—the number of correct predictions divided by 90—and inspect which categories are confused.

![Numbered explanation: 1 split 600 photos; 2 freeze; 3 fine-tune; 4 start fresh; 5 compare validation results before testing the selected model.](https://raw.githubusercontent.com/Mansi130101/Blog/main/posts/illustrations/transfer-learning-in-practice-freeze-fine-tune-or-start-fresh.png)

*AI-assisted illustration: The hypothetical comparison uses 420 training, 90 validation, and 90 test images. Steps 2–4 describe alternatives, each given ten epochs; step 5 explains selection.*

These are proposed procedures, not reported experiment results. A ten-epoch comparison favors quick adaptation and may disadvantage training from scratch; it cannot establish which approach would win with a larger budget.

## Choose evidence over attachment

Prefer freezing if it meets your needs. Consider fine-tuning if validation errors suggest the features need adaptation, and starting fresh if you have a concrete reason to reject the pretrained starting point.

One spiritual parallel comes from the *Bhagavad Gita*. Krishna teaches Arjuna about acting without attachment to action's fruits while cautioning against inaction in 2.47; 2.48 discusses equanimity in success and failure.

Interpretations vary. Here, the modern analogy is simply to run the comparison carefully without becoming attached to a favorite approach—not to treat scripture as technical evidence or a guarantee of accuracy.

## Your turn

Write down your data size, available pretrained model, and training budget. Choose a frozen baseline, then define what validation evidence would justify changing it.

What limitation in your current dataset would make you hesitate to trust the winning score?

## Summary notes

- Freeze first when a suitable pretrained model offers a useful baseline.
- Fine-tune when validation evidence supports adapting its features.
- Start fresh for concrete compatibility or resource reasons, not novelty.
- Keep test data untouched and interpret short comparisons within their limits.

---

*AI-generated content.*
