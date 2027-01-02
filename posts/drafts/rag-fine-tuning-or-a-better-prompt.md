A customer asks whether an opened pair of headphones can be returned. Your AI support assistant replies politely, confidently, and with a policy your shop does not have. Should you rewrite its instructions, connect it to your documents, or train it further?

Those options address different problems. The useful starting question is not which technique is most advanced, but what the assistant is missing: clear direction, relevant information, or a learned pattern of behavior.

## One shop, three different problems

Consider a hypothetical online shop building a support assistant. Assume the shop has a current returns policy, approved example replies, and a requirement that answers be brief and identify the policy supporting them.

The assistant might fail by writing long replies, answering without the current policy, or repeatedly ignoring the shop’s required response format. These failures can appear together, but they do not necessarily share a cause.

## A better prompt clarifies the task

A prompt is the instruction and context supplied to a model. For this shop, a better prompt might request a short answer, require a supporting policy passage, and tell the assistant to acknowledge when the supplied information is insufficient.

This is a sensible first move when the task is vague or the desired format is unclear. Adding a few approved examples can also demonstrate what a good reply looks like without changing the model itself.

But instructions cannot supply facts they never receive. Asking the assistant to use the latest returns policy does not give it access to that policy, and even clear instructions do not guarantee compliance.

## RAG supplies relevant information

Retrieval-augmented generation, or RAG, retrieves material from an external collection and supplies it to the model as context for an answer. Here, the collection would contain the shop’s policy documents.

For the headphone question, the system would retrieve relevant returns passages before drafting a reply. This can make changing policies available without retraining the model, provided the document collection is maintained.

RAG still has weak points: retrieval can miss the right passage, documents can conflict, and the model can misread what it receives. A citation helps someone inspect an answer; it does not automatically make that answer correct.

![Numbered explanation: 1 identify the shop's failure, 2 clarify instructions, 3 retrieve policy, 4 consider behavior training, 5 evaluate replies.](https://raw.githubusercontent.com/Mansi130101/Blog/main/posts/illustrations/rag-fine-tuning-or-a-better-prompt.png)

*AI-assisted illustration: The hypothetical shop separates unclear instructions, missing policy information, and inconsistent behavior before choosing an intervention and checking its replies.*

## Fine-tuning teaches recurring patterns

Fine-tuning means updating a model’s learned parameters using additional training examples. For the shop, carefully prepared examples could teach a recurring response structure or specialized language that prompting alone handles inconsistently.

It is not usually the first choice for keeping changing policy facts current. Training examples can become outdated, and fine-tuning requires suitable data, evaluation, and ongoing maintenance; it does not guarantee factual accuracy.

The approaches can work together. A prompt defines the task, RAG supplies policy passages, and fine-tuning may improve consistent behavior if testing shows a persistent need.

## Evaluate effort, not the label

In the Bhagavad Gita, Krishna teaches Arjuna about action without attachment to its fruits and cautions against inaction in 2.47. One interpretation emphasizes responsible effort without treating results as fully controllable; interpretations differ.

The modern analogy is limited: choose a justified intervention, then examine its results. This spiritual teaching is not technical evidence for any AI method. For the shop, testing replies against its actual policy matters more than assuming a sophisticated technique will succeed.

## Your turn

Take several representative support questions and classify each failure as unclear instructions, missing information, or inconsistent behavior. Change the smallest relevant component and compare the answers against the policy and required format.

Which failure would remain even if your instructions were perfectly clear?

## Summary notes

- Improve prompts when instructions or examples are unclear.
- Use RAG when answers need accessible, maintained information.
- Consider fine-tuning for persistent, learnable behavior patterns.
- Evaluate combinations against real requirements; no method guarantees correctness.

---

*AI-generated content.*
