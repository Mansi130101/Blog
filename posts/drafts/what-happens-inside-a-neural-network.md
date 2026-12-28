*This article was generated with AI assistance.*

You pick up a banana. It looks yellow, but feels firm. Is it ready to eat?

A neural network can turn observations into a prediction. To see how, follow
one banana through a tiny network. No miniature brain or mysterious intuition
is required: just a few calculations.

## The situation: two clues, one question

Imagine two hypothetical measurements, each between zero and one:

- **Yellowness: 0.8.** Zero means not yellow; one means very yellow.
- **Softness: 0.3.** Zero means firm; one means very soft.

Our question is whether to label the banana "ready." These features simplify
reality, and readiness depends partly on preference. A real system would need
consistent measurements and a clear definition of its target.

For now, every weight and bias is chosen to make the arithmetic easy. This is
an illustrative example, not a trained or tested banana classifier.

![Four stages: input features, hidden weighted sums, ReLU, and an output score of about 0.69](https://raw.githubusercontent.com/Mansi130101/Blog/main/posts/illustrations/what-happens-inside-a-neural-network.png)

*AI-assisted illustration: Illustrative weights, not a trained banana classifier. A score is not a verified probability.*

## Follow the banana through the network

First, each input connects to two hidden units, A and B. "Hidden" simply means
the units sit between the input and the final answer.

Each connection applies a **weight**, controlling its contribution. Each unit
also adds a **bias**, an adjustable offset:

```text
A = 1 x yellowness - 1 x softness + 0.1
  = 0.8 - 0.3 + 0.1 = 0.6

B = -0.5 x yellowness + 1 x softness + 0
  = -0.4 + 0.3 = -0.1
```

Next comes **ReLU**, an activation function: keep positive values and replace
negative values with zero. A stays **0.6**; B becomes **0**.

Why add that rule? Without nonlinear operations between them, ordinary
weighted-sum layers could collapse into one weighted-sum layer. Nonlinearity
allows more complicated relationships.

The output unit combines the hidden values:

```text
Output calculation = 2 x A - 1 x B - 0.4
                   = 1.2 - 0 - 0.4
                   = 0.8
```

A **sigmoid** function converts 0.8 into a value between zero and one:
approximately **0.69**. If the application chooses a threshold of 0.5, it
labels this banana "ready."

That does **not** establish a 69% chance of readiness. Our parameters are
invented. Even a trained model's probability-like scores need evaluation.

## Where learning fits into the story

In training, examples come with target answers. A loss function measures
prediction error. Backpropagation calculates how the parameters affect that
error, and an optimizer adjusts them to try to reduce it.

During ordinary prediction, the learned parameters stay fixed. Information
moves through the network in a **forward pass**, just as it did here.

The important distinction is between tracing a calculation and trusting its
result. Useful predictions also require suitable data, meaningful evaluation,
and attention to unfamiliar situations.

## Summary notes

- Inputs turn observations into numbers the network can use.
- Weights and biases combine those numbers; activations add nonlinearity.
- A forward pass produces a score, not automatic evidence of accuracy.
- Training adjusts parameters; evaluation checks whether predictions are useful.

---

*AI-generated content.*
