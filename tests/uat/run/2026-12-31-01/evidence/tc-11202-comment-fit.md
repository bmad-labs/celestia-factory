**[Asmoday · Operations Director]**

**This change fits your direction.**

**Before:** The order page showed only the state of the order: paid, packed or sent.

**Now:** The order page also shows the expected day of the delivery. When that day changes, the page shows the new day and the old one.

**Why:** You want a buyer to always know where an order is, and never have to ask you. The delivery day answers the question that the state alone leaves open: when does it arrive?

```mermaid
flowchart LR
    A["Buyer opens the order page"] --> B["State: paid, packed or sent"]
    A --> C["New: expected day of the delivery"]
    C --> D{"Did the day change?"}
    D -->|"No"| E["Shows the day"]
    D -->|"Yes"| F["Shows the new day and the old one"]
```

<!-- factory-agent=operations-director; key=blueprint-review:42:7f03438d6a0a -->
