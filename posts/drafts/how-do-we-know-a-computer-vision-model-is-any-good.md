Imagine a hypothetical apple-picking robot examining a photograph. Its vision model draws eight rectangles around what it thinks are apples, and the result looks convincing—until you notice two rectangles around leaves and several apples without rectangles.

Is the model good? That depends on which mistakes matter, and whether its rectangles actually locate the fruit.

## Start with a clearly counted example

Suppose our photograph contains **10 apples**, each marked with a reference rectangle. These reference annotations represent the answers we will evaluate against, though real annotations can contain errors or ambiguity.

The model produces **8 bounding boxes**: rectangles intended to locate objects. Under the matching rule we will define below, six boxes correctly match six different apples; the other two surround leaves.

That leaves **4 missed apples**. We now have three useful counts: six correct detections, two false alarms, and four misses.

## Precision: can we trust a detection?

**Precision measures how many reported detections are correct.** For our photograph:

**Precision = correct detections ÷ all detections = 6 ÷ 8 = 75%.**

The two leaf detections reduce precision. For the hypothetical robot, these false alarms could mean wasted attempts to pick something that is not fruit.

Precision answers, “When the model says apple, how often is it right?” It does not tell us how many apples the model overlooked.

## Recall: how much did we find?

**Recall measures how many actual objects were detected.** Using the same photograph:

**Recall = correctly detected apples ÷ actual apples = 6 ÷ 10 = 60%.**

The four missed apples reduce recall. A model could report only one obvious apple and avoid false alarms, yet leave most of the harvest untouched.

Precision and recall therefore describe different mistakes. Neither percentage alone tells us whether this robot is ready to work.

## Intersection over union: does the box fit?

A rectangle can surround an apple loosely or barely touch it. **Intersection over union**, usually shortened to **IoU**, measures overlap between a predicted box and a reference box.

The intersection is their shared area. The union is the total area covered by either box, counting the shared area only once.

For one of our six correct detections, suppose both boxes have an area of **100 square pixels**, and their intersection is **80 square pixels**. Their union is therefore **100 + 100 − 80 = 120 square pixels**, so **IoU = 80 ÷ 120 ≈ 0.67**.

For this example, a detection counts as correct only if it identifies an apple and matches an unmatched reference apple with **IoU of at least 0.50**. All six correct detections meet that rule; each apple can be counted only once.

![1: Count 10 apples and 8 predictions. 2: Precision is 6/8, or 75%. 3: Recall is 6/10, or 60%. 4: One matched box has IoU 80/120, about 0.67.](https://raw.githubusercontent.com/Mansi130101/Blog/main/posts/illustrations/how-do-we-know-a-computer-vision-model-is-any-good.png)

*AI-assisted illustration: 1 establishes the counts; 2 explains false alarms through precision; 3 explains misses through recall; 4 calculates overlap for one match. Matches require IoU of at least 0.50 and one detection per apple.*

IoU measures box overlap, not whether the robot can successfully grasp the fruit. The matching threshold is an evaluation choice, not a universal definition of usefulness.

## Judge the work without worshipping the score

In the *Bhagavad Gita* 2.47–2.48, Krishna addresses Arjuna about action, attachment to its fruits, and equanimity in success and failure. One interpretation encourages diligent effort without making outcomes the sole basis of judgment; interpretations vary.

Our modern analogy is limited: examine mistakes carefully rather than becoming attached to an impressive percentage. This spiritual teaching is not evidence that any evaluation method works.

## Your turn

For your own application, decide whether false alarms, misses, or poorly fitted boxes are most costly. Then evaluate separate, representative test images using documented matching rules and model confidence settings—the cutoff for accepting predictions.

Our single photograph illustrates arithmetic, not reliable performance across orchards, lighting conditions, or apple varieties. Which mistake would you investigate first, and why?

## Summary notes

- Precision exposes false alarms: our example scores 75%.
- Recall exposes missed objects: our example scores 60%.
- IoU measures box overlap and helps define a match.
- Useful evaluation needs representative images and explicit rules.

---

*AI-generated content.*
