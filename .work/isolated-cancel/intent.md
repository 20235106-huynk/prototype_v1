# Intent: isolated-cancel

Two problems found in the review of the child process that reads files:
1. Cancelling isolated.run() (a reading that ran out of time, a worker shutting down) leaves the thread and the child running for up to TIME_LIMIT_SEC. With MAX_CHILDREN threads busy, every other file waits, and the process cannot exit.
2. _limit_memory() runs outside the try in _child_main. Where the limits cannot be set, the child dies silently and every file is reported as "quá nặng".

Out of scope: the values of the limits, MAX_CHILDREN, what the parsers do.
