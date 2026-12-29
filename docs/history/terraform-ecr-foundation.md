# Historical foundation exercise — superseded

This records the earlier ECR/24-object deployment. Do not use it as a current runbook.
Use [the current Terraform guide](../terraform-worker.md). Historical paths below are references.

# Step 2 — learn Terraform by deploying one finite worker

## Where we are

The owner approved deployment on December 26, 2026. Terraform imported eight existing hosting resources without updating them and created the 15 worker-foundation resources. A tested Linux ARM64 image was pushed to ECR and pulled by its immutable registry digest; one task definition was registered. The isolated Fargate acceptance task passed and stopped with exit code 0, with zero active tasks remaining. The final Terraform plan reports no changes across all 24 managed objects.

This completes Step 2's infrastructure/read-only execution gate. Private input orchestration, paid narration limits/recovery, production publication cutover and scheduling remain later gates. The registered default entrypoint is still the deployment acceptance check, not an unattended production renderer.

Start with the hosting-adoption walkthrough (`terraform-hosting.md`) for the change from the original worker-only plan. The earlier saved worker-only plan is superseded.

Read this alongside the linear installation plan (`personal-installation-plan.md`). The agent handles the commands and evidence; the owner reviews the resource/permission/cost choices. Code validation is not proof of a successful AWS task. Step 2 was completed with the evidence below; the remaining instructions explain how to reproduce the installation.

## The Terraform model, using familiar S3 concepts

An S3 bucket exists in AWS whether or not Terraform knows about it. Terraform's **configuration** describes objects it should manage; its **state** connects a resource address in code to an actual AWS object ID. Our bucket/distribution already exist, so native **import blocks** link their current identities to the declared resources. Import does not automatically guarantee preservation: the accompanying plan must also show no updates, deletion or replacement for all eight hosting objects. We use the same resource definitions to create hosting for a new installation by leaving adoption disabled.

A **provider** is the AWS API integration Terraform installs. A **resource** is an AWS object it manages. A **data source** reads or calculates information without claiming ownership; our worker IAM-policy-document data sources render local policy JSON; the small delivery policy uses `jsonencode`. A **variable** is installation-specific input. An **output** exposes a managed object's resulting ID for a later command. A reference such as `aws_vpc.worker.id` also tells Terraform the dependency order, so a subnet cannot be created before its VPC.

`init` installs the provider and prepares local working metadata. `fmt` and `validate` check the files. `plan` compares configuration, state and AWS observations and previews changes. `apply` executes a reviewed plan and writes state as work completes. Apply is not an atomic transaction: if one AWS API fails, some earlier resources can already exist; retain state and re-plan, rather than deleting state and starting over. Re-running a successful plan should show no changes. Plan itself does not guarantee the deploying identity has every permission required by apply.

## Does Terraform need to be installed?

Terraform has both a configuration language (HCL, in `.tf` files) and a command-line program. A file describes the desired infrastructure; it does not execute itself. This is similar to a `compose.yaml` file needing Docker Compose to interpret it. The Terraform CLI reads the files, loads the AWS provider, calculates a plan, calls AWS APIs during apply, and records managed identities in state.

The CLI must be available wherever deployment commands run. For this exercise it is a version-pinned executable in the ignored local tools directory, rather than a system-wide install. Our GitHub validation job installs its own CLI on the runner. A future approved deployment workflow could run Terraform there or in a managed execution service, so every user does not need a laptop installation. CI currently validates only and has no AWS deployment credentials.

Terraform is not installed in the podcast image, does not narrate episodes and does not run continuously. Deployed AWS resources keep working when Terraform exits. A future schedule will launch jobs through AWS; it will not run `terraform apply` for every episode. The local state file still needs protection and backup, even though the running AWS resources do not depend on the laptop staying on.

See the Terraform CLI documentation (`https://developer.hashicorp.com/terraform/cli`) and how Terraform works (`https://developer.hashicorp.com/terraform/intro`).

## Components and why they exist

| Terraform resource | AWS concept | Purpose |
| --- | --- | --- |
| S3 bucket/configuration/policy, CloudFront distribution/OAC | Existing hosting, adopted | One shared bucket with separate prefixes and distribution-bound delivery access. URLs, media and current configuration are preserved. |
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

The first pass has eight existing hosting objects to import plus 15 new worker resources: repository, cluster, logs, four IAM resources and eight network resources. The second adds the task definition, for 24 managed objects total. These are configuration/permission/network objects, not 24 running services. Data sources do not count as created AWS objects. There is no ECS service, load balancer, NAT gateway, queue, database or schedule.

The public subnet is a cost-conscious choice for intermittent jobs. Each launched task explicitly gets a temporary public IPv4 address; subnet-wide automatic assignment is disabled. A public IP does not create an inbound listener or rule. HTTPS egress is internet-wide, not a domain allowlist. This design would need reassessment for stricter egress requirements. The execution role's ECR authentication action uses `Resource = "*"` because that API has no repository-level scope; image download permissions are scoped to this repository.

## Files to explore in order

1. `versions.tf` (`../infra/personal/versions.tf`): Terraform/provider constraints and expected account guard. `.terraform.lock.hcl` records the selected provider version and signed-package checksums. It is committed; provider upgrades are deliberate.
2. `variables.tf` (`../infra/personal/variables.tf`): region, expected account, AZ, bucket/prefix and optional existing secret/key ARNs. Private values are supplied from an ignored file. There are no static AWS credentials in configuration.
3. `main.tf` (`../infra/personal/main.tf`): worker resources, explicit worker tags and dependencies. Hosting is in `hosting.tf` (`../infra/personal/hosting.tf`), adoption in `imports.tf` (`../infra/personal/imports.tf`), and observed hosting settings in `hosting-variables.tf`.
4. `outputs.tf` (`../infra/personal/outputs.tf`): values used to push the image and launch a task.
5. `tests/` (`../infra/personal/tests/`): mocked task-boundary tests and real locally rendered IAM-policy tests with fake credentials. These do not provision AWS resources.

Only generic configuration goes in the public repository. No secret version/value resource is used: future ECS injection accepts existing Secrets Manager ARNs, with optional customer-managed KMS key permissions. The first test has an empty secret map, so no speech credential is fetched. The current state bucket uses SSE-S3, so no state KMS grant is required. Later writer access and paid-job controls require their own review.

## State and private files

For this first single-operator installation, use an explicit local state path in a permission-restricted, ignored installation directory outside the public engine checkout. Keep its backups together. This is an intentional local backend, not remote/team state. The plan, state and variable files can contain private infrastructure identifiers even when outputs are marked sensitive. Git ignore is not encryption: protect the device and make an encrypted backup after apply and after any state-changing operation. Do not copy the state into the content template, chat or CI artifacts.

Before adding CI-based Terraform apply or another operator, migrate to a separately reviewed private, versioned S3 state backend with native `use_lockfile = true`; do not reuse the delivery prefix. A backend bucket must exist before it can store its own configuration's state. No DynamoDB table is needed for native S3 locking. Keep the state backend outside ordinary worker teardown. This migration is a later deployment-operations prerequisite, not a reason to add shared automation today.

Set the following shell variables to absolute paths for your local installation; they are paths, not credentials:

```sh
export AWS_PROFILE=commute-podcast
export TF_ROOT_DIR=/absolute/path/to/engine/infra/personal
export TF_INSTALL_DIR=/absolute/path/to/private/installation
mkdir -p "$TF_INSTALL_DIR"
chmod 700 "$TF_INSTALL_DIR"
# Copy terraform.tfvars.example into TF_INSTALL_DIR and fill in actual identifiers privately.
terraform -chdir="$TF_ROOT_DIR" init -input=false -lockfile=readonly
terraform -chdir="$TF_ROOT_DIR" fmt -check
terraform -chdir="$TF_ROOT_DIR" validate
terraform -chdir="$TF_ROOT_DIR" test
terraform -chdir="$TF_ROOT_DIR" plan -input=false \
  -state="$TF_INSTALL_DIR/terraform.tfstate" \
  -var-file="$TF_INSTALL_DIR/installation.tfvars.json" \
  -out="$TF_INSTALL_DIR/hosting-adoption.tfplan"
```

A `.tfvars.json` file is JSON, whereas `.tfvars` uses HCL as in the example; use matching contents/extension. Actual installation inputs are already prepared privately for this owner. Terraform was installed locally for this exercise, not globally. These examples explain the workflow; the owner need not repeat the agent's work.

For a fresh reviewed plan, the apply command is below. The owner's original saved plan has already been applied; do not reapply it. Generate a fresh plan for later changes:

```sh
terraform -chdir="$TF_ROOT_DIR" apply \
  -state="$TF_INSTALL_DIR/terraform.tfstate" "$TF_INSTALL_DIR/hosting-adoption.tfplan"
```

Use the same explicit state path for subsequent plans, apply, output, state inspection and teardown. Do not run a bare apply with a different local state location. Do not hand-edit state. If a saved plan is stale, regenerate and review it. Provider/account authentication is supplied through the AWS profile, not committed inputs.

## The deployment sequence we will perform together

1. **Review:** inspect the combined hosting-adoption/foundation plan, require zero hosting updates and review narrow permissions/costs below. No cloud changes so far.
2. **Foundation:** apply only that approved plan to record eight imports and create 15 worker resources, back up private state and run a fresh no-change plan. Confirm the original distribution URL and feed still work. Check the effective ECR scanning configuration; account-level enhanced Inspector scanning may affect scan charges.
3. **Image:** push the tested ARM64 image under a unique release tag into the new ECR repository. Retrieve its registry manifest digest; verify its architecture. Set that digest in the private inputs. Docker's local image ID is not the registry digest.
4. **Task recipe:** plan again. Expect only one new task definition. Check the resolved command, volume, roles, secrets map and digest; stop for review if permissions, existing resources or unrelated configuration differ. Apply the approved task definition plan and check for no drift.
5. **Isolated run:** manually launch one Fargate task with the output network configuration, platform `1.4.0`, no ECS Exec and no command overrides. Capture its task ARN privately, wait for STOPPED, inspect the worker exit code and logs. The acceptance command verifies scratch, lists one object in the allowed private prefix, reads at most one byte without logging it, and requires unscoped bucket listing to be denied. It fails if the prefix is empty rather than claiming object-read success. If it does not stop within ten minutes, explicitly stop it and diagnose; Fargate has no automatic per-task deadline in this definition. `stopTimeout` is graceful shutdown time, not a job-runtime limit.
6. **Evidence:** require successful exit, sanitized acceptance output, no secret injection, no production writes and no lingering RUNNING/PENDING task. A successful RunTask submission alone is insufficient. Step 3 starts only after this gate passes.

The image-declared `/work` volume preserves its non-root ownership when ECS initializes the task volume. `TMPDIR=/work` provides temporary storage with a read-only root. Docker smoke tests cover that path; the AWS run must still verify actual Fargate behavior. Scratch is ephemeral, not a checkpoint or Terraform state store. Fargate includes 20 GiB task storage by default. Later generation will use existing private S3 durability and separately verified recovery.

## Verified deployment evidence — December 26, 2026

- Foundation apply: eight imports, 15 additions, zero updates/deletions. Existing hosting was adopted without reconfiguration.
- Release: reviewed application commit `bb59deb`, Linux ARM64, ECR digest-pinned pull verified against the locally tested image. The registry digest and installation identifiers are retained privately.
- Task recipe: one definition registered; empty API defaults are explicit so repeated plans do not propose a spurious replacement. No added Linux capabilities, port mappings, system controls or inherited volumes; scratch is an ordinary task volume, not configured-at-launch EBS.
- Actual Fargate run: STOPPED, exit code 0; about 27 seconds from started to stopped. Logs confirm scratch write/read, private-prefix listing, bounded object read, outside-list denial, and no speech request. This verifies the AWS volume, network, role and logging path rather than assuming Docker behavior transfers unchanged.
- Operations: zero active tasks afterward. A client-side log-read timeout was recovered by reading the same saved task identity with another log API; no second task was launched.
- Hosting: unchanged CloudFront configuration, bucket policy/versioning/public-access settings, same 72-item feed/hash, HTTP200 feed, HTTP206 audio range and HTTP403 existing private-state canary.
- Convergence: fresh post-run Terraform plan has zero additions, updates or deletions. Protected local state/backups are outside the public engine checkout on the FileVault-enabled local volume. These are local backups, not an off-device recovery service.

No paid narration, publication writer cutover, automated schedule or production secret injection was enabled. The current protected publisher remains in place. The procedures above are the repeatable deployment recipe, not instructions to launch additional acceptance tasks automatically.

## Cost review — December 21, 2026, us-west-2

No free-tier credits, Savings Plans or Spot discounts are assumed. The regional AWS price list currently gives Linux ARM64 Fargate $0.03238 per vCPU-hour and $0.00356 per GiB-hour. At 0.5 vCPU plus 1 GiB, compute is $0.01975/hour. Add $0.005/hour for one public IPv4 while allocated: **about $0.02475 per running task-hour**, including image-download/startup time, subject to AWS minimum billing.

| Example | Compute plus task IPv4 |
| --- | ---: |
| One ten-minute task | About $0.0041 |
| One ten-minute task each day, 30 days | About $0.124/month |
| Three fifteen-minute tasks daily, 30 days | About $0.557/month |
| One task accidentally running continuously for 730 hours | About $18.07/month |

These are workload illustrations, not enforced caps or measured runtime. ECR private storage is approximately $0.10/GB-month (for example $0.03 for 0.3 GB stored). Retained releases accumulate; this first slice intentionally does not auto-delete rollback images. CloudWatch Standard ingestion is $0.50/GB and storage $0.03/GB-month before applicable allowances; logs expire after 14 days. Charges may include account-level enhanced image scanning, data transfer, taxes and future selected secrets. Existing S3/CloudFront costs continue separately. Speech API costs are excluded and there is no speech call in this acceptance. There is no standing NAT, load balancer or running service charge in this design. Job deadlines, alerts and enforced paid-request limits are later gates, so the monthly examples are not a total bill promise.

Sources: Fargate pricing (`https://aws.amazon.com/fargate/pricing/`), Oregon ECS price list (`https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonECS/current/us-west-2/index.json`), VPC IPv4 pricing (`https://aws.amazon.com/vpc/pricing/`), ECR pricing (`https://aws.amazon.com/ecr/pricing/`), Oregon CloudWatch price list (`https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonCloudWatch/current/us-west-2/index.json`), ECS volume behavior (`https://docs.aws.amazon.com/AmazonECS/latest/developerguide/bind-mounts.html`), Terraform S3 locking (`https://developer.hashicorp.com/terraform/language/backend/s3`).

## Recovery and teardown

Keep the current publisher and delivery untouched. If apply partially fails, preserve state, inspect the error and re-plan against the same state location. If a task fails, inspect exit/logs and stop any live task before retrying. Do not repeatedly launch tasks without checking their status.

Before worker teardown, stop running tasks and disable any future launcher. Generate a destroy plan against the same state path and review it. ECR deliberately refuses deletion while images remain; explicitly choose which release images to retain/export before clearing it. The hosting resource blocks use `prevent_destroy`, so a whole-root destroy is intentionally rejected while those blocks remain present. Worker retirement needs a reviewed worker-only removal plan that leaves hosting managed and running. Removing hosting declarations also removes their lifecycle guards; do not remove them or their state entries casually. Never delete state as a way to delete infrastructure. With local state, retain a protected final backup and cleanup evidence.

## Learning checkpoint

After this slice, explain which file owns each AWS component, why an ECS cluster is not a running server, what distinguishes execution and task roles, why a public IP does not grant inbound access, why scratch and Terraform state differ from S3 episode checkpoints, how two Terraform passes resolve the repository/image dependency, and why a no-change plan is useful evidence after apply.
