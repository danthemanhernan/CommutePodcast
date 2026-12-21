# Step 2 — learn Terraform by deploying one finite worker

## Where we are

The implementation is ready for review, not yet applied. The first saved installation plan adds 15 worker-foundation resources, changes none and destroys none. Existing S3 buckets, CloudFront, bucket policies and the current publisher are outside this root's ownership. A second pass registers one task definition after an image has actually been uploaded and its registry digest verified. The default task verifies scratch and read-only private S3 access, then exits: no narration, publication or scheduler. It lists one object, reads at most one byte without logging it, and confirms unscoped bucket listing is denied.

Read this alongside [the linear installation plan](personal-installation-plan.md). The agent handles the commands and evidence; the owner reviews the resource/permission/cost choices. Code validation is not proof of a successful AWS task. Step 2 finishes only after the reviewed deployment and isolated task exit/logs are verified.

## The Terraform model, using familiar S3 concepts

An S3 bucket exists in AWS whether or not Terraform knows about it. Terraform's **configuration** describes objects it should manage; its **state** connects a resource address in code to an actual AWS object ID. Existing hosting is deliberately not declared as a bucket resource here, so this deployment cannot adopt or recreate it by accident. Its bucket name/prefix are inputs used only to construct read-only IAM permissions.

A **provider** is the AWS API integration Terraform installs. A **resource** is an AWS object it manages. A **data source** reads or calculates information without claiming ownership; our IAM-policy-document data sources render local policy JSON. A **variable** is installation-specific input. An **output** exposes a managed object's resulting ID for a later command. A reference such as `aws_vpc.worker.id` also tells Terraform the dependency order, so a subnet cannot be created before its VPC.

`init` installs the provider and prepares local working metadata. `fmt` and `validate` check the files. `plan` compares configuration, state and AWS observations and previews changes. `apply` executes a reviewed plan and writes state as work completes. Apply is not an atomic transaction: if one AWS API fails, some earlier resources can already exist; retain state and re-plan, rather than deleting state and starting over. Re-running a successful plan should show no changes. Plan itself does not guarantee the deploying identity has every permission required by apply.

## Components and why they exist

| Terraform resource | AWS concept | Purpose |
| --- | --- | --- |
| `aws_ecr_repository.worker` | Private image repository | Stores the tested executable image, with immutable tags and push scanning. |
| `aws_ecs_cluster.worker` | Logical grouping for tasks | Organizes jobs; this does not start a server or an ECS service. |
| `aws_ecs_task_definition.worker[0]` | Versioned launch recipe, second pass | Pins image digest, ARM64, 0.5 vCPU, 1 GiB memory, command, roles, logs and scratch volume. Registering it does not run it. |
| `aws_cloudwatch_log_group.worker` | Private operational logs | Holds each task's output, automatically retained for 14 days. Do not log private script bodies or credentials. |
| Two `aws_iam_role` resources | Short-lived identities | ECS uses the execution role for image/log bootstrap; the app uses the task role for S3 reads. |
| Two `aws_iam_role_policy` resources | Narrow permission documents | Execution: this ECR repo/log group, optional explicitly selected secret ARNs. Task: list/get one private S3 prefix; no write/delete/publish. |
| `aws_vpc.worker` | Dedicated network | Isolates the installation from the existing default VPC; no peering. |
| `aws_subnet.worker` | One AZ's address range | Places a standalone job. One subnet is sufficient for this manual personal-use slice. |
| Internet gateway, route table, route, association | Outbound route | Lets a launched task reach HTTPS endpoints without a standing NAT gateway. |
| Security group and egress rule | Task network rules | No inbound ports; outbound TCP 443. AWS's VPC DNS resolver remains available. |

The first pass has 15 resources: repository, cluster, logs, four IAM resources and eight network resources. The second adds the task definition, for 16 managed resources total. Data sources do not count as created AWS objects. There is no ECS service, load balancer, NAT gateway, queue, database or schedule.

The public subnet is a cost-conscious choice for intermittent jobs. Each launched task explicitly gets a temporary public IPv4 address; subnet-wide automatic assignment is disabled. A public IP does not create an inbound listener or rule. HTTPS egress is internet-wide, not a domain allowlist. This design would need reassessment for stricter egress requirements. The execution role's ECR authentication action uses `Resource = "*"` because that API has no repository-level scope; image download permissions are scoped to this repository.

## Files to explore in order

1. [`versions.tf`](../infra/worker/versions.tf): Terraform/provider constraints, expected account guard and common tags. `.terraform.lock.hcl` records the selected provider version and signed-package checksums. It is committed; provider upgrades are deliberate.
2. [`variables.tf`](../infra/worker/variables.tf): region, expected account, AZ, bucket/prefix and optional existing secret/key ARNs. Private values are supplied from an ignored file. There are no static AWS credentials in configuration.
3. [`main.tf`](../infra/worker/main.tf): resources and dependencies. Start with ECR and logs, then networking, roles, and the final task definition.
4. [`outputs.tf`](../infra/worker/outputs.tf): values used to push the image and launch a task.
5. [`tests/`](../infra/worker/tests/): mocked task-boundary tests and real locally rendered IAM-policy tests with fake credentials. These do not provision AWS resources.

Only generic configuration goes in the public repository. No secret version/value resource is used: future ECS injection accepts existing Secrets Manager ARNs, with optional customer-managed KMS key permissions. The first test has an empty secret map, so no speech credential is fetched. The current state bucket uses SSE-S3, so no state KMS grant is required. Later writer access and paid-job controls require their own review.

## State and private files

For this first single-operator installation, use an explicit local state path in a permission-restricted, ignored installation directory outside the public engine checkout. Keep its backups together. This is an intentional local backend, not remote/team state. The plan, state and variable files can contain private infrastructure identifiers even when outputs are marked sensitive. Git ignore is not encryption: protect the device and make an encrypted backup after apply and after any state-changing operation. Do not copy the state into the content template, chat or CI artifacts.

Before adding CI-based Terraform apply or another operator, migrate to a separately reviewed private, versioned S3 state backend with native `use_lockfile = true`; do not reuse the delivery prefix. A backend bucket must exist before it can store its own configuration's state. No DynamoDB table is needed for native S3 locking. Keep the state backend outside ordinary worker teardown. This migration is a later deployment-operations prerequisite, not a reason to add shared automation today.

Set the following shell variables to absolute paths for your local installation; they are paths, not credentials:

```sh
export AWS_PROFILE=commute-podcast
export TF_WORKER_DIR=/absolute/path/to/engine/infra/worker
export TF_INSTALL_DIR=/absolute/path/to/private/installation
mkdir -p "$TF_INSTALL_DIR"
chmod 700 "$TF_INSTALL_DIR"
# Copy terraform.tfvars.example into TF_INSTALL_DIR and fill in actual identifiers privately.
terraform -chdir="$TF_WORKER_DIR" init -input=false -lockfile=readonly
terraform -chdir="$TF_WORKER_DIR" fmt -check
terraform -chdir="$TF_WORKER_DIR" validate
terraform -chdir="$TF_WORKER_DIR" test
terraform -chdir="$TF_WORKER_DIR" plan -input=false \
  -state="$TF_INSTALL_DIR/terraform.tfstate" \
  -var-file="$TF_INSTALL_DIR/installation.tfvars.json" \
  -out="$TF_INSTALL_DIR/foundation.tfplan"
```

A `.tfvars.json` file is JSON, whereas `.tfvars` uses HCL as in the example; use matching contents/extension. Actual installation inputs are already prepared privately for this owner. Terraform was installed locally for this exercise, not globally. These examples explain the workflow; the owner need not repeat the agent's work.

After reviewing and authorizing the exact plan, the apply command is:

```sh
terraform -chdir="$TF_WORKER_DIR" apply \
  -state="$TF_INSTALL_DIR/terraform.tfstate" "$TF_INSTALL_DIR/foundation.tfplan"
```

Use the same explicit state path for subsequent plans, apply, output, state inspection and teardown. Do not run a bare apply with a different local state location. Do not hand-edit state. If a saved plan is stale, regenerate and review it. Provider/account authentication is supplied through the AWS profile, not committed inputs.

## The deployment sequence we will perform together

1. **Review:** inspect the saved foundation plan, narrow permissions and costs below. No cloud changes so far.
2. **Foundation:** apply only that approved plan, back up private state and run a fresh no-change plan. Check the effective ECR scanning configuration; account-level enhanced Inspector scanning may affect scan charges.
3. **Image:** push the tested ARM64 image under a unique release tag into the new ECR repository. Retrieve its registry manifest digest; verify its architecture. Set that digest in the private inputs. Docker's local image ID is not the registry digest.
4. **Task recipe:** plan again. Expect only one new task definition. Check the resolved command, volume, roles, secrets map and digest; stop for review if permissions, existing resources or unrelated configuration differ. Apply the approved task definition plan and check for no drift.
5. **Isolated run:** manually launch one Fargate task with the output network configuration, platform `1.4.0`, no ECS Exec and no command overrides. Capture its task ARN privately, wait for STOPPED, inspect the worker exit code and logs. The acceptance command verifies scratch, lists one object in the allowed private prefix, reads at most one byte without logging it, and requires unscoped bucket listing to be denied. It fails if the prefix is empty rather than claiming object-read success. If it does not stop within ten minutes, explicitly stop it and diagnose; Fargate has no automatic per-task deadline in this definition. `stopTimeout` is graceful shutdown time, not a job-runtime limit.
6. **Evidence:** require successful exit, sanitized acceptance output, no secret injection, no production writes and no lingering RUNNING/PENDING task. A successful RunTask submission alone is insufficient. Step 3 starts only after this gate passes.

The image-declared `/work` volume preserves its non-root ownership when ECS initializes the task volume. `TMPDIR=/work` provides temporary storage with a read-only root. Docker smoke tests cover that path; the AWS run must still verify actual Fargate behavior. Scratch is ephemeral, not a checkpoint or Terraform state store. Fargate includes 20 GiB task storage by default. Later generation will use existing private S3 durability and separately verified recovery.

## Cost review — December 21, 2026, us-west-2

No free-tier credits, Savings Plans or Spot discounts are assumed. The regional AWS price list currently gives Linux ARM64 Fargate $0.03238 per vCPU-hour and $0.00356 per GiB-hour. At 0.5 vCPU plus 1 GiB, compute is $0.01975/hour. Add $0.005/hour for one public IPv4 while allocated: **about $0.02475 per running task-hour**, including image-download/startup time, subject to AWS minimum billing.

| Example | Compute plus task IPv4 |
| --- | ---: |
| One ten-minute task | About $0.0041 |
| One ten-minute task each day, 30 days | About $0.124/month |
| Three fifteen-minute tasks daily, 30 days | About $0.557/month |
| One task accidentally running continuously for 730 hours | About $18.07/month |

These are workload illustrations, not enforced caps or measured runtime. ECR private storage is approximately $0.10/GB-month (for example $0.03 for 0.3 GB stored). Retained releases accumulate; this first slice intentionally does not auto-delete rollback images. CloudWatch Standard ingestion is $0.50/GB and storage $0.03/GB-month before applicable allowances; logs expire after 14 days. Charges may include account-level enhanced image scanning, data transfer, taxes and future selected secrets. Existing S3/CloudFront costs continue separately. Speech API costs are excluded and there is no speech call in this acceptance. There is no standing NAT, load balancer or running service charge in this design. Job deadlines, alerts and enforced paid-request limits are later gates, so the monthly examples are not a total bill promise.

Sources: [Fargate pricing](https://aws.amazon.com/fargate/pricing/), [Oregon ECS price list](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonECS/current/us-west-2/index.json), [VPC IPv4 pricing](https://aws.amazon.com/vpc/pricing/), [ECR pricing](https://aws.amazon.com/ecr/pricing/), [Oregon CloudWatch price list](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonCloudWatch/current/us-west-2/index.json), [ECS volume behavior](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/bind-mounts.html), [Terraform S3 locking](https://developer.hashicorp.com/terraform/language/backend/s3).

## Recovery and teardown

Keep the current publisher and delivery untouched. If apply partially fails, preserve state, inspect the error and re-plan against the same state location. If a task fails, inspect exit/logs and stop any live task before retrying. Do not repeatedly launch tasks without checking their status.

Before worker teardown, stop running tasks and disable any future launcher. Generate a destroy plan against the same state path and review it. ECR deliberately refuses deletion while images remain; explicitly choose which release images to retain/export before clearing it. Deleting this root removes its worker logs/network/roles/cluster, not recordings, hosting or a separately managed state backend. Never delete state as a way to delete infrastructure. With local state, retain a protected final backup and cleanup evidence.

## Learning checkpoint

After this slice, explain which file owns each AWS component, why an ECS cluster is not a running server, what distinguishes execution and task roles, why a public IP does not grant inbound access, why scratch and Terraform state differ from S3 episode checkpoints, how two Terraform passes resolve the repository/image dependency, and why a no-change plan is useful evidence after apply.
