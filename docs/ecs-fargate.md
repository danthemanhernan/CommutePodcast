# Why this application uses ECS with Fargate

ECS orchestrates the job: a task definition describes the image, CPU/memory, roles, network and
command; a task is one execution of that definition. A cluster groups these executions logically.
Fargate supplies the managed compute that runs them. They are complementary parts of this
installation, not competing choices. The comparison is **ECS on Fargate** versus **ECS on EC2**.

Think of ECS as the dispatcher and Fargate as a workbench hired for one job. GHCR holds the sealed
toolbox (image); S3 stores the durable inputs, recordings and feed after the workbench is released.

| Option | What the owner manages | Cost/operating fit |
|---|---|---|
| ECS on Fargate (selected) | Image, task resources, roles, job logic and network rules | Intermittent work; no worker server left running between jobs |
| ECS on EC2 | Above plus instance capacity, operating-system upkeep and container-host management | Can lower unit cost at sustained utilization or with existing spare capacity |

Our finite ARM64 task requests 0.5 vCPU and 1 GiB, runs Python/ffmpeg, and stops. There is no ECS
service maintaining a permanently running worker. Fargate removes instance provisioning/patching
and fits the expected few personal jobs. It has startup/image-pull latency and less host control;
its unit compute price is not guaranteed to beat a well-utilized EC2 instance. GitHub-hosted minutes
may also be cheaper/free within allowances. The choice here favors simple AWS job execution with
narrow IAM and durable S3 state, not a claim of universal lowest cost.

Linux Fargate is billed for requested resources from image download until termination, by the
second with a one-minute minimum—not just the seconds the CPU is busy. ECS adds no orchestration
fee for this Fargate setup. With no task running, there is no Fargate worker compute charge;
S3, CloudFront, retained logs and other usage can still cost money.

## Small cost illustration

AWS's Oregon price list checked December 30, 2026 lists Linux ARM vCPU at $0.03238/vCPU-hour and
memory at $0.00356/GiB-hour. For the selected 0.5 vCPU / 1 GiB:

`(0.5 × $0.03238 + 1 × $0.00356) = $0.01975 per running hour`

Ten billed minutes are about **$0.00329 compute**. One temporary public IPv4 address at $0.005/hour
adds about **$0.00083**, for roughly **$0.00413 (0.41 cents)** before logs, storage, transfer, speech,
taxes and discounts. This is an illustration, not an invoice, fixed episode price or budget limit.
Narration duration is not worker runtime: downloading a saved 14-minute MP3 does not require a
14-minute publishing task. Refresh rates before a later cost decision. Avoid adding a standing
NAT gateway or Spot-interruption recovery merely to optimize a few tiny manual jobs.

Sources: [ECS architecture](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/ecs-configuration.html),
[standalone tasks](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/standalone-tasks.html),
[ECS pricing](https://aws.amazon.com/ecs/pricing/), [Fargate billing](https://aws.amazon.com/fargate/pricing/),
[Oregon price list](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonECS/current/us-west-2/index.json),
[public IPv4 pricing](https://aws.amazon.com/vpc/pricing/).
