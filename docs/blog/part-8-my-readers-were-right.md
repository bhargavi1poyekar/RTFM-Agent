# My Readers Were Right: Smaller Chunks, Fewer Knobs, and a Test for Missing Pages

![Cover: two reader comments, "Trained on 128 tokens, 256 is where it truncates" and "71% to 53% is a swing of three questions", next to the RTFM robot; a scoreboard shows "right page first" rising from 64% with 230-token chunks to 78% with 102-token chunks](images/part8-cover.png)

### Part 8 of "Building RTFM": three reader comments, three experiments, and the biggest search improvement of the project so far

---

I've been writing this series in public mostly to keep myself honest. I didn't expect readers to actually **improve the project**.

Two comments, one on Part 5 and one on Part 6, turned into the three experiments in this post. One of them gave the biggest jump in search quality I've had so far. Another one ended with me **not** shipping something that looked better. Both outcomes were worth it.

---

## Comment 1: "256 is just where it truncates" ✂️

On Part 5, where I proudly measured that every chunk fit inside the model's **256-token** limit, a reader wrote:

> *"The model card says all-MiniLM-L6-v2 was trained on 128-token sequences, 256 is just where it truncates... I'd give the Part 6 exam a 128 budget run too."*

I had treated 256 as "the size the model is happy with." It's not. It's **the point where the model stops reading.** The model *learned* on pieces of **128** tokens. Anything longer is something it reads, but was never trained to summarise well.

And there's a second problem on top. The model turns a chunk into one list of numbers by **averaging** over every token in it. So in a long chunk, the one sentence that actually answers your question gets **watered down** by everything around it.

The reader measured exactly that, for the question *"stop an EC2 instance"*:

- against the right sentence **on its own**: similarity **0.709**
- the same sentence inside a **128-token** chunk: **0.594**
- inside a **254-token** chunk: **0.468**

Same sentence, same question. The more text around it, the less the search can "see" it. 🫥

### The experiment 🧪

So, smaller chunks. How small?

- The model reads **128** tokens.
- 2 of those are special start and end markers the model adds itself.
- Every chunk starts with its **name tag** from Part 5 (like `s3 > client > put_object`), and the longest one is 24 tokens.

128 − 2 − 24 = **102 tokens** per chunk.

I didn't want to throw away the old index in case this was worse, so I built the new one **side by side**, in a separate folder, and ran the Part 6 exam against both. Same questions, same search code, only the chunk size changed.

![230-token vs 128-token budget, on the 36 practice questions: right page first 63.9% vs 77.8%; right page in top 5 97.2% vs 94.4%; MRR 0.789 vs 0.837; full answers correct with the 8B model, 7 vs 8 of 12; chunks in the index 16,808 vs 32,176](images/part8-chunk-results.png)

**Right page first: 64% → 78%.** That's five more questions out of 36 getting the right page at the very top. The biggest single improvement in the project so far. 🎉

And it reached all the way to the answers. With the same AI model (Llama 3.1 8B, from Part 7), **8 of 12** answers were now fully correct, up from 7, and **all 12** called the right method.

### Not everything went up 👀

The top-5 score dropped, from **97.2% to 94.4%**. That's **one question**: *"Check the status of a CloudFormation stack."* The right page is `describe_stacks`. With smaller chunks, the search now prefers a page called `stack_status`, which sounds like a perfect match, but describes a *property* of a stack, not the call that fetches it.

I can live with that trade. Five questions gained at the top, against one lost from the top 5, is a clear win.

The index also **doubled**, from 16,808 to 32,176 chunks. Smaller pieces means more of them. Searching is still instant, and the build takes about 20 minutes on my laptop, so that's fine too.

> **Lesson:** I had fitted the chunks to the model's **reading limit.** I should have fitted them to its **training length.** "Measure in the model's own units" (Part 5) was right, but I measured against the wrong limit.

## Comment 2: "That's a swing of three questions" 🎲

On Part 6, a different reader wrote:

> *"The sealed envelope paid for itself, though with 17 test questions each one is worth about 6 points, so 71% to 53% is a swing of three questions."*

Fair. 100% ÷ 17 questions ≈ 6 points each. My dramatic headline, hybrid search **falling from 71% to 53%**, was three questions changing places.

I still believe the result, though, and here's why: those three weren't random. They all failed **the same way**, with the keyword search grabbing a surface word ("AMI", "SSH", "item") and ignoring what was being asked. A pattern is much harder to explain away as luck than a number is.

But the comment changed how I write about results. **A percentage hides how few questions it's made of.** From here on, when the sample is small, I'll say how many questions moved, not just the percentage.

### "Have you tried weighting it?" ⚖️

The same reader suggested a fix for hybrid search: **weighted** merging. Instead of counting the keyword search and the meaning search equally, give the keyword search a smaller vote.

Two quick results first:

- With the new smaller chunks, plain hybrid search **lost even on the practice questions** (69% vs 78% for meaning search alone). It doesn't even win at home anymore.
- So I tried weighting, on the practice questions only. I tested **8 different settings.** The best one gave the keyword search **one-tenth** of a vote.

That best setting scored a little higher than meaning search alone. How much higher? **One question.**

And this is where Part 6's sealed envelope comes back. I tried 8 settings on 36 questions and picked the winner. If you try enough settings, one of them **will** win by a question, by luck. That's not an improvement, that's the search engine memorising my practice paper.

So weighted hybrid search is **in the code, and off by default.** If it can win on **fresh** questions it has never seen, it gets switched on.

> **Lesson:** the more knobs you try on a small exam, the less a small win means. Count your attempts, not just your best score.

## Comment 3: a test for missing pages 🕳️

The same comment had one more idea, and it was aimed at the most embarrassing moment in Part 6: when I found out the crawler had quietly stopped **halfway through EC2's operations**, alphabetically, because it ran out of page budget.

The reader's point: you shouldn't need an exam to find that. **Check what's in the library against a list of what should be there.**

And it turns out that list already exists on my laptop. `botocore`, the library underneath boto3, ships with an **official list of every operation** for every AWS service. So the new test:

1. Takes the docs pages the crawler saved for each service.
2. Compares them with botocore's list of that service's operations.
3. **Fails if any service has less than 95%** of its operations.

I ran it on the **old** crawl first, to check it would have caught the problem. It did: EC2 had **484 of 830 operations (58%)**, and the test failed loudly. (Part 6 said 486 of 834. The numbers are slightly different because this test counts against botocore's own list, which is more precise.)

On the current crawl, every service is at **98 to 100%.** ✅

> **Part 4's lesson was "count things and check them against the goal."** Now the goal is a test, so I can't forget to check.

## Being honest, again 🙋

- **These results are on the practice questions**, and only 36 of them. The 128-token result (five questions gained) is solid. Anything that won by one question is not.
- **The sealed test set was already opened** in Part 6, so it can't settle these decisions cleanly. I still need **fresh questions** that I didn't write. If you use boto3, the offer from Part 6 stands: tell me a question you've actually had to look up, and it goes into the next exam, unseen. 🙏
- **12 answers is a small exam** for the AI, too. 7 → 8 is a nudge in the right direction, not proof on its own.

## Where we are 🗺️

- ✅ chunks sized to what the model was **trained on** (102 tokens), not just what it can read
- ✅ right page first: **64% → 78%**; right page in the top 5: **94%**
- ✅ **8 of 12** answers fully correct with a local model
- ✅ a test that fails if the crawler misses pages, checked against AWS's own list
- ✅ one more "no" to a fancier technique that only won by one question
- ✅ **126** automated tests

Three comments, three experiments, one big win, and one more thing not shipped. Thank you, both of you. This project is better because you read it closely. 💛

Next, I want to answer the question this whole project is named after: **does the code it writes actually work?** Right now, I check that it *looks* right. The next step is to run it.

See you in Part 9!

---

*🧭 Building RTFM, the series:*
1. I'm Teaching an AI to Read the Manual
2. How to Scrape 2,300 Docs Pages Without Getting Kicked Out
3. Chunky Business: I Was Silently Throwing Away Half My Data
4. Zero Errors, Totally Wrong Data
5. Embeddings and Vector Search, and Why I Stopped Guessing Token Counts
6. Evaluating Retrieval: My Fancy Hybrid Search Lost to the Simple One
7. My AI Wrote a Confident IAM Policy for a Permission That Doesn't Exist
8. **My Readers Were Right: Smaller Chunks, Fewer Knobs, and a Test for Missing Pages** ← you are here
