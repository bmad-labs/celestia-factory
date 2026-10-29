# Source IDEA — AI Software Factory idea (verbatim)

Given by the user in chat, 2026-10-29, with the `/bmad-prd` request. Copied without edits, including spelling.

Context line from the user: "I got the problem like in `AI Makes Us WAY Faster but Fries Our Focus`. I want to improve the agent communication and build AI software factory."

```
# AI Software Factory

## Define

The organized agents and workflows that can automated and consistently deliver software base on the blueprint provided by Human

## Imagination

I create intent, prd, architecture and technical design documents with BMAD-METHOD. Then give them as the blueprint to the factory. The factory then operate agents and workflows with BMAD-METHOD to delivery the pull request of implemented feature to GitHub.

Inside the factory's lab agents already working on the implement feature multiple turn with planning -> coding -> review -> testing -> back to planning or coding, until all the thing passed. They delivery the pull request.

There're higher level agent in factory call supervisor. It will review the pull request against the user blueprint and plan. Commenting the things wrong, not good enough, improvement, suggestions. The leader agent of the lower layer capture the comment, it can feedback to ask the supervisor for deeper intent and reason or update/replan to the labs for implementation.

If the PR cannot merge during 3 feature back and fix cycles. Then notify to user for recure. 

The labs agents work as the developers, they do the cycle coding->test->self-review -> coding -> .... Until their story finished.

There is another agent that even higher level call the administrator. It job is looking at the operation history including the progress of feature, lower agents diary (supervisor, leader, labs, lab's agents), the metrics of product development. Analyze the efficiency of the factory, interview the other agents to understand what they need to do the job better. It collect and analyze everything, then research the best practices people do on the internet and with it own opinion. Finally, create the proposal for update the factory or improve the blueprint to make the factory better and better overtime.

## Agent design
 Each agent have specific config for model, effort and compact percent effecioncy for it.

Each agent have a folder to story  dairy, journal, decisions (Kind of small memory)

## Lab design

Each lab have a folder for storing communication files, each files is a channel for comminucation such as general, dev1->dev2, dev1 -> validator,....

Each lab have a wiki folder (follow Karpathy Wiki style) for storing the shared memory of the lab, what it done, why, what it achive, how it archive that result, what decision had been maded,...

## Factory design

Factory have folder to store communication files, each files is a channel

Factory have a wiki folder (follow Karpathy Wiki style) for storing the shared memory of the lab, what it done, why, what it archive, how it archive that result, what decision had been made,...

## Communication model

Agents need to try it best to find the answer for their concern/question in project spec, intent, prd, architecture, technical design, knowledge base. 

The agent try their best to finished the job, working in team to solving complex problem, choosing the best approach to overcome the situation. Only ask user when cannot found that answer in documents or team cannot decided. 

Only  leader, PO or higher level can  ask user. Lower level report to their lead

The communication need to transparant in  commnication file, and github PR if decision related to github PR. Create github issue if needed

Leader  agent report the progress to user  when it finished epic or feature.
Because the user  never view the  factory  in detail. Therefore, when talk with user, agents need to  not use deep technical term . Or explain detail if they need confirm technical things

# Best practices to make agent work better:
- Express what you care about clearly. The more agent understand what we care about, the better result
- Clear thinking and embedded the clear thinking into the product
```
