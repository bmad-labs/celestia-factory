# TC-hq-01: Help goes one step at a time

Proves the ladder of FR-34 on the real runner: the Lab mate is asked first, and the Delivery Manager only after it.

**Status**: NOT RUN

**Host / environment**: the VM `factory-lab`, the shared harness `$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its
scratch home `/tmp/cfuat-37/home`.

**Harness gate**: Control YES: the case calls the real `celestia help-request` against the real runner. Observation YES:
the result is read from `help/requests.jsonl` and the inbox files, not from the command's answer.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-hq-01: the Lab mate cannot help

**Priority**: High
**Design Ref**: `01-project-structure/modules.md` `OpenHelpUseCase`, `ReplyHelpUseCase`; FR-34, D8

**Given** a harness home whose `lab-1-general` Channel holds the Delivery Manager, `lab-1-dev` and `lab-1-validator`  
**When** `lab-1-dev` runs `celestia help-request open`  
**Then** `help/requests.jsonl` holds one `help.opened` with `helpers` `["lab-1-validator"]`  
**And** the inbox of the Delivery Manager holds no `help` item  

**When** `lab-1-validator` runs `celestia help-request reply` with `--reply cannot-help`  
**Then** within 5 seconds the log holds `help.moved-up` with `reason` `cannot-help`, and a new `help.opened` at step `delivery-manager`  
**And** the inbox of the Delivery Manager holds one `help` item  

## Cleanup

- [ ] Stop the harness and remove `/tmp/cfuat-37`  
