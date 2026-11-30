# Part 1 – Running the tests: problems found and how they were solved

Command that kept failing:

```bash
uv run --with pytest python -m pytest -v tests/test.py
```

## Problem 1 – pytest crashed before running any test

```
Error while loading plugin "pytest11".
PluginValidationError: Plugin 'launch_testing' for hook 'pytest_pycollect_makemodule'
Argument(s) {'path'} are declared in the hookimpl but can not be found in the hookspec
```

**Cause:** `~/.bashrc` runs `source /opt/ros/jazzy/setup.bash` (ROS 2). That sets
`PYTHONPATH=/opt/ros/jazzy/lib/python3.12/site-packages` for every terminal, so
*every* Python program sees ROS's packages. pytest automatically loads any
installed plugin, including ROS's `launch_testing`, which was written for an
old pytest API (`path` argument, removed in pytest 8/9) → crash.

A second, smaller issue: `uv run` used the repo's old `.venv`, which was left
half-broken by an interrupted Checkov upgrade.

**Fix:** run pytest with `PYTHONPATH` removed and in a clean temporary
environment:

```bash
env -u PYTHONPATH uv run --no-project --with pytest python -m pytest -v tests/test.py
```

ROS is not modified – it keeps working in other terminals. This is wrapped in
`tests/run_tests.sh`.

Result after the fix: tests run, **12 passed, 4 failed** (all SSH tests).

## Problem 2 – all SSH tests timed out (req09, req12, req13, req16)

```
ssh: connect to host 3.81.46.23 port 22: Connection timed out
```

Debugging, step by step (rule out one layer at a time):

| Check | Command | Result |
|---|---|---|
| Can my network do SSH at all? | connect to `github.com:22` | open → not blocked locally |
| Is the instance healthy? | `aws ec2 describe-instance-status` | running, 2/2 checks ok |
| Network ACL | `aws ec2 describe-network-acls` | allow all → OK |
| Route table | `aws ec2 describe-route-tables` | `0.0.0.0/0 → igw` → OK |
| Security group | `aws ec2 describe-security-group-rules` | TCP 22 from `123.23.142.135/32` → looks OK |
| Is my public IP stable? | `curl https://checkip.amazonaws.com` vs `curl http://checkip.amazonaws.com` | **HTTPS → .135, HTTP → .138** |

**Cause:** the ISP (carrier-grade NAT) sends traffic out through a **pool of
public IPs**, not one. `checkip` over HTTPS reported `.135`, so the security group
only allowed `123.23.142.135/32`, but SSH connections left through a different
address in the pool → the security group silently dropped them → timeout (a
security group drops, it never answers "refused").

**Proof:** temporarily added a rule for `123.23.142.128/28` (the 16 addresses
`.128–.143`) → port 22 opened immediately. The temporary rule was then removed.

**Fix:** set the `MY_IP_CIDR` GitHub secret to `123.23.142.128/28` and redeploy.
Still a narrow range (16 addresses of our own ISP), far from `0.0.0.0/0`, and
`test_req14` verifies the rule equals exactly this value.

## How to run the tests now

```bash
export MY_IP_CIDR=123.23.142.128/28      # same value as the GitHub secret
eval "$(ssh-agent -s)" && ssh-add ~/.ssh/nt548-key
tests/run_tests.sh                        # expect: 16 passed
```

## Lesson for the report

"Allow only my IP" assumes the client has **one fixed public IP**. Behind CGNAT
or a proxy that is not true. In production you would avoid opening SSH to the
Internet altogether and use **AWS Systems Manager Session Manager** (works through
the instance's IAM role – the one we attached for CKV2_AWS_41) or a VPN.
