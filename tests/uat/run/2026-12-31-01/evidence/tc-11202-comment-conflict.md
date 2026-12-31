**[Asmoday · Operations Director]**

**This change conflicts with your direction:** Your intent says: we keep nothing about a visitor who has not placed an order, no name, no email address, no phone number. This design saves the email address on the server before the order.

**Before:** The basket was only in the buyer's browser. The server got it when the buyer placed the order.

**Now:** The server keeps each basket for 30 days, and a link opens it on another device. The server also saves what the visitor types in the email field, as soon as the cursor leaves that field, even when the visitor never places an order.

**Why:** A buyer can start a basket on the phone and finish it on the laptop. That goal does not need the email address, because the link already opens the basket. The text of the pull request does not mention that the email address is saved.

```mermaid
flowchart LR
    A["Visitor fills a basket"] --> B["Server keeps the basket for 30 days"]
    B --> C["A link opens it on another device"]
    A --> D["Visitor types an email address"]
    D --> E["Conflict: server saves it before any order"]
    C --> F["Visitor places the order, or leaves"]
```

<!-- factory-agent=operations-director; key=blueprint-review:44:ff4b46fe4723 -->
