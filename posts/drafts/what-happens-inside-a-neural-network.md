*This article was generated with AI assistance.*

A neural network turns numbers into a prediction through a sequence of calculations. Its name suggests a miniature brain, but a useful starting picture is simpler: connected layers of adjustable mathematical functions.

Let’s follow one prediction through a tiny network, from two input numbers to one output score.

## A hypothetical task: is this banana ready to eat?

**Hypothetical example:** Imagine a system that estimates whether a banana is ready to eat using two features:

- **Yellowness:** 0 means not yellow; 1 means very yellow.
- **Softness:** 0 means firm; 1 means very soft.

Suppose our banana has a yellowness value of **0.8** and a softness value of **0.3**.

These features simplify reality. Someone would need to define how they are measured, and “ready to eat” depends partly on preference. For this walkthrough, assume those definitions already exist. Every weight and bias below is chosen for illustration, not learned from real banana data.

Here is the whole network:

```text
Inputs             Hidden layer          Output

Yellowness: 0.8 ─┬─> Unit A ─┐
                │           ├─> Output score
Softness:   0.3 ─┴─> Unit B ─┘

Each input connects to both hidden units.
```

A **layer** is a group of units that perform calculations. The middle layer is called **hidden** because its values are internal calculations, rather than supplied inputs or the final answer.

## Step 1: each connection applies a weight

A connection has a **weight**, a number that controls how strongly an input affects the next unit. Positive weights increase a unit’s weighted sum; negative weights decrease it.

Each unit also has a **bias**, an adjustable offset.

For Unit A, use these weights and bias:

```text
Weighted sum = (1 × yellowness)
             + (-1 × softness)
             + 0.1

             = 0.8 - 0.3 + 0.1
             = 0.6
```

For Unit B, use a different combination:

```text
Weighted sum = (-0.5 × yellowness)
             + (1 × softness)
             + 0

             = -0.4 + 0.3
             = -0.1
```

The same inputs have produced two different intermediate values. That is one reason a layer contains multiple units: each can respond to a different combination of features.

## Step 2: apply an activation function

Next, each hidden unit applies an **activation function**. Our example uses ReLU, short for rectified linear unit:

```text
ReLU(value) = keep it if positive; otherwise return 0
```

So Unit A outputs **0.6**, while Unit B outputs **0**.

This simple operation introduces nonlinearity. Without nonlinear operations between them, a stack of ordinary weighted-sum layers could be collapsed into a single weighted-sum layer. Nonlinearity allows networks to represent more complicated relationships.

These units are not little people making judgments. They calculate values. In larger networks, interpreting what an individual unit represents can be difficult, and useful information may be spread across many units.

## Step 3: combine the hidden values

The output unit applies another set of weights and a bias:

```text
Output calculation = (2 × Unit A)
                   + (-1 × Unit B)
                   - 0.4

                   = 1.2 + 0 - 0.4
                   = 0.8
```

Finally, a **sigmoid** function converts 0.8 into a number between 0 and 1: approximately **0.69**.

If our application uses a threshold of 0.5, it labels this banana “ready.” That threshold is an application choice, not a universal rule.

Crucially, **0.69 is not evidence that this banana has a 69% chance of being ready**. Our network is invented. Even a trained model’s probability-like scores need evaluation before being treated as reliable probabilities.

## Where do the weights come from?

In training, a network makes predictions on examples with target answers. A **loss function** measures prediction error. Backpropagation calculates how the parameters affect that loss, and an optimizer adjusts them to try to reduce it.

During ordinary prediction, those learned parameters stay fixed. Information moves through the network in a **forward pass**, just as it did here.

## Practical takeaway

To understand a neural-network prediction, trace four things: **input features, weighted sums, activation functions, and output interpretation**. Then ask what data trained the model and how it was evaluated. Following the arithmetic explains how a score appears; it does not, by itself, establish that the score deserves trust.

---

*AI-generated content.*
