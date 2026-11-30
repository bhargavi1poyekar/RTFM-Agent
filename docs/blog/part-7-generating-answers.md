# My AI Wrote a Confident IAM Policy for a Permission That Doesn't Exist

![Cover: the RTFM robot next to an answer card with a cited download_file call and an IAM policy; a red NOT FOUND stamp marks the invented action "s3:downloadFile"](images/part7-cover.png)

### Part 7 of "Building RTFM": handing the right pages to an AI, getting back code, permissions and citations, and checking the parts that are easy to get wrong

---

At the end of [Part 6](#), my search engine could find the right docs page in its top 5 for **96%** of my exam questions.

That's the librarian. It finds the books. It doesn't answer your question.

This post is about the other half: handing those pages to an AI and getting back what the project promised in Part 1:

1. **Working Python code**
2. **The exact IAM permissions** that code needs
3. **Citations**, so you can check every claim against the official docs

And, because a reader asked for it, a fourth thing: **an automatic check that the AI isn't inventing permissions.** That check turned out to be the most useful thing I built in this step. 🕵️

---

## Picking a model: local first 🏠

I wanted the AI to run **on my own laptop**, for three reasons:

- **Free.** No bill for every test run, and I run a lot of test runs.
- **Private.** Nothing leaves the machine.
- **No API keys** for readers who want to try it.

So I used **Ollama**, a free tool that downloads open models and runs them locally. I tried two of Meta's Llama models:

- **Llama 3.2, 3B** (3 billion parameters): small and fast
- **Llama 3.1, 8B**: about 2.5 times bigger, and slower

My laptop has no graphics card, so everything runs on the CPU. More on what that costs later. 🐢

I also didn't want to be stuck with one provider. The code talks to the AI through one tiny interface: *"here's a system message and a user message, give me text back."* Ollama, OpenAI and Anthropic each have a small adapter behind it, and a single setting in the config file picks which one is used. Swapping to a hosted model later is a one-line change.

## The prompt: numbered sources and strict rules 📜

The search engine returns the 5 best chunks. Each one goes into the prompt with a number and its URL:

```
[1] https://boto3.amazonaws.com/.../s3/client/upload_file.html
s3 > client > upload_file
Upload a file to an S3 object...

[2] https://boto3.amazonaws.com/.../s3/bucket/upload_file.html
...
```

Then the rules, which boil down to:

1. **Only use methods, parameters and IAM actions that appear in the excerpts.** Never guess an API name.
2. If the excerpts don't answer the question, reply with **one exact sentence**: *"I couldn't find this in the Boto3 docs I have."* An exact sentence means the code can detect it, instead of guessing whether the AI was being polite or actually stuck.
3. **Cite excerpts by number**, like `[2]`.
4. Reply in a **fixed format**: a short explanation, one Python code block, one JSON IAM policy.

That last rule matters more than it looks. A fixed format means the program can **pull the answer apart**: the code, the policy, and which sources were cited. And once you can pull it apart, you can check it.

### A gotcha I caught before it bit me 🪤

Ollama has a **context window**: the maximum amount of text the model can read at once. The default depends on the version. And when a prompt is too long, Ollama **doesn't throw an error.** It quietly cuts off the *start* of the prompt.

Guess what's at the start of my prompt? **The rules.** 😬

A model that never sees "only use the excerpts" will happily answer from memory, and nothing would tell me. My prompts measure about 900 to 1,300 tokens, so I set the window explicitly to 4,096 instead of trusting whatever default the installed version has.

> **Silent truncation, again.** Part 3 was the embedding model quietly ignoring half my text. This is the same bug in a different place. When a limit exists, set it yourself and check you're under it.

## A good answer ✅

Here's a real one, from the 8B model:

> **Q:** *"How do I upload a local file to an S3 bucket?"*
>
> To upload a local file to an S3 bucket, you can use the `upload_file` method... [1][2]
>
> ```python
> import boto3
>
> s3 = boto3.client('s3')
> s3.upload_file('path/to/local/file.txt', 'my-bucket', 'my-key.txt')
> ```
>
> ```json
> {
>   "Version": "2012-10-17",
>   "Statement": [{
>     "Effect": "Allow",
>     "Action": "s3:PutObject",
>     "Resource": "arn:aws:s3:::my-bucket/my-key.txt"
>   }]
> }
> ```

Right method, right permission, scoped to one object instead of the whole bucket, and it cites the pages it used. 🎉

Not every answer looked like that.

## The answer that looked just as good, and wasn't 🚩

> **Q:** *"Download an object from S3 to a file on disk"*

The code was correct: `s3.download_file('my-bucket', 'path/to/object', 'path/to/downloaded/file')`. Citation, fine. And the policy:

```json
"Action": "s3:downloadFile"
```

Looks reasonable. Same style as the good answer. Confidently formatted.

**There is no such permission.** The real one is `s3:GetObject`. The AI took the method name, `download_file`, and turned it into something that *sounds* like an IAM action.

Another one: asked how to make a presigned URL (a temporary link to a private file), it gave the permission `s3:GeneratePresignedUrl`. Also not real. A presigned URL is signed **on your own machine**, with no call to AWS, so there's no permission for creating one. What matters is that whoever signs it is allowed `s3:GetObject`.

Here's why this scared me more than broken code would. **Broken Python fails loudly**, the moment you run it. A broken policy fails **later**, as an `AccessDenied` error, possibly in production, possibly for someone who trusted the policy *because it looked so official*. And they'll go looking for the problem everywhere except the policy.

A reader of Part 1 suggested exactly this: check every permission the AI writes. So I did. 💛

## The IAM check: every permission gets a verdict 🔍

After the AI answers, the program reads the policy, pulls out every action, and checks each one against **the docs**:

![The four verdicts. Grounded: a retrieved page supports it, for example ec2:RunInstances from ec2 client run_instances. In docs: real, but not in what was retrieved, for example s3:GetObject added to a bucket-policy answer. Not found: no such operation anywhere in the docs, likely invented, for example s3:downloadFile. Too broad: a wildcard, for example s3:*](images/part7-verdicts.png)

The main idea: almost every IAM action is named after an API operation. `ec2:RunInstances` goes with `run_instances`, `s3:PutObject` with `put_object`. The library already has **2,800 docs pages**, one per operation. So:

- If the action matches **one of the pages the AI was given**, it's **grounded**. The evidence is right there in the answer's sources.
- If it matches a page **somewhere else in the library**, it's real, but the AI didn't get it from its sources. Worth a look.
- If it matches **nothing at all**, it's probably made up. 🚩
- And `s3:*` is never least-privilege, whatever the docs say.

`s3:downloadFile`: **not found**. `s3:GeneratePresignedUrl`: **not found**. My favourite catch was `put-bucket-lifecycle-configuration`, which is the AWS **command-line** name for an operation, pasted where an IAM action should go: **not found**.

## The checker had bugs too, and real answers found them 🐛

My first version of the checker passed every test I wrote for it. Then I ran it on real AI answers, and it was wrong three times.

**1. `s3:UploadFile` would have passed.** `upload_file` has its own docs page, so by my rule, `s3:UploadFile` matched a page and looked real. But `upload_file` isn't an AWS operation at all. It's a **convenience helper** built into boto3 that calls `PutObject` behind the scenes. There is no `s3:UploadFile` permission.

Fix: a small list of boto3 helpers, and the real permissions each one needs. `upload_file` → `s3:PutObject`, `download_file` → `s3:GetObject`.

**2. A sample API response was counted as a policy.** Small models sometimes paste an example of what AWS *returns* into the JSON block, instead of a policy. My parser said "valid JSON, great." Fix: a policy must have a `Statement`.

**3. `ec2:describe_instances` was marked grounded.** IAM doesn't care about uppercase vs lowercase, so I lowercased everything before comparing. But I also threw away the underscores, so `describe_instances` matched `DescribeInstances`. IAM **does** care about underscores: `ec2:describe_instances` isn't a valid action. Fix: lowercase, but keep the underscores.

> **Test the checker on real output, not just on the mistakes you imagined.** I wrote tests for the mistakes I expected. The AI made different ones.

### What it still can't catch 🙈

One more real answer, to *"Copy an object from one bucket to another"*:

```json
"Action": "s3:CopyObject"
```

My checker says **grounded**, because there's a `copy_object` docs page. But `s3:CopyObject` **isn't a real IAM action** either. Copying needs `s3:GetObject` on the source and `s3:PutObject` on the destination.

IAM action names *usually* match API names, but not always, and my check only compares names. So a "not found" means **"go and check this"**, and a "grounded" isn't a guarantee. Fixing that properly needs AWS's real list of IAM actions per service. It's on the list.

## An exam for answers 📝

Part 6 gave the search engine an exam. Now the whole answer gets one.

I took **12 of the practice questions** and scored each answer automatically:

- **Right method:** does the code call the method from the right page?
- **Cites the right page**
- **Grounded policy:** every action in the policy is grounded
- **Fully correct:** all three at once

![Llama 3.2 3B vs Llama 3.1 8B on 12 practice questions: right method 10 vs 11, cites the right page 8 vs 11, every policy action grounded 7 vs 7, fully correct 5 vs 7, median time per answer 60 seconds vs 115 seconds on a laptop CPU](images/part7-models.png)

A few things stood out:

- **The 3B model sometimes didn't cite anything at all**, even though the rules ask for it. The 8B followed the format much better.
- **Both models got a fully grounded policy only 7 times out of 12.** A bigger model doesn't fix invented permissions. That's exactly why the check exists.
- **Speed hurts.** About **two minutes per answer** for the 8B, on a laptop CPU. Fine for an experiment, not for a product. A graphics card, or a hosted model, would fix that.

I picked the **8B** as the default. Being right matters more than being fast for a tool whose whole job is to be trustworthy.

**A caveat about these numbers:** 12 questions, one run each, and the AI has a little randomness turned on. A difference of one question is noise. 5 vs 7 is a hint, not a law.

## It's an API now 🔌

The whole pipeline sits behind one endpoint:

```
POST /api/v1/query
{"question": "How do I upload a file to S3?"}
```

and returns the explanation, the code, the policy, **a verdict for every permission**, and the sources (each marked cited or not). If Ollama isn't running, you get a clear "service unavailable" error with the reason, instead of a crash.

## Where we are 🗺️

- ✅ answers with **code, a policy and citations**, from a model running on my laptop
- ✅ every permission checked: **grounded, in docs, not found, or too broad**
- ✅ three checker bugs found by real answers, and fixed
- ✅ an exam for full answers: **7 of 12 fully correct** with the 8B model
- ✅ one honest blind spot (`s3:CopyObject`), written down

While I was building this, two readers left comments on Parts 5 and 6 that I couldn't stop thinking about. One said my chunks were **still too big**, and was very specific about why. The other said my headline result was **three questions**.

They were both right. That's **Part 8.** 👀

---

*🧭 Building RTFM, the series:*
1. I'm Teaching an AI to Read the Manual
2. How to Scrape 2,300 Docs Pages Without Getting Kicked Out
3. Chunky Business: I Was Silently Throwing Away Half My Data
4. Zero Errors, Totally Wrong Data
5. Embeddings and Vector Search, and Why I Stopped Guessing Token Counts
6. Evaluating Retrieval: My Fancy Hybrid Search Lost to the Simple One
7. **My AI Wrote a Confident IAM Policy for a Permission That Doesn't Exist** ← you are here
8. My Readers Were Right: Smaller Chunks, Fewer Knobs, and a Test for Missing Pages
