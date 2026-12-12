# Glossary

**Runner**: a registered dispatch target for DeepSeek work. Only an enabled runner
named in the registry may receive a worker.
_Avoid_: worker, agent (those are what runs on it)

**Worker host**: the machine a runner's workers execute on, such as `alma-worker` or a
worker box.
_Avoid_: server, VM (too specific)

**Workspace box**: an instabox sandbox created for a person's Orca workspace. It may
hold the person's GitHub Secret.
_Avoid_: box (ambiguous), sandbox (ambiguous)

**Worker box**: a long-lived instabox sandbox that serves as a worker host for
DeepSeek work. It lives in an instabox org of its own and holds no Secret besides the
capped provider key.
_Avoid_: box (ambiguous), cloud worker (names the idea, not the thing)
