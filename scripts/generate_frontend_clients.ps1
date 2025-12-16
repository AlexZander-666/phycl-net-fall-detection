param(
    [string]$SpecRoot = "api-specs"
)

Write-Host "Generating TypeScript REST client for console-app..."
pnpm dlx openapi-typescript-codegen --input "$SpecRoot/openapi.yml" --output "frontend/console-app/src/api"

Write-Host "Generating TypeScript REST client for elder-client..."
pnpm dlx openapi-typescript-codegen --input "$SpecRoot/openapi.yml" --output "frontend/elder-client/src/api"

Write-Host "Generating agent.proto bindings for technician-app..."
protoc `
  --proto_path="$SpecRoot/proto" `
  --dart_out="frontend/technician-app/lib/generated" `
  agent.proto events.proto policy.proto

Write-Host "Generating Rust bindings for elder-client gRPC bridge..."
protoc `
  --proto_path="$SpecRoot/proto" `
  --rust_out="frontend/elder-client/src-tauri/generated" `
  agent.proto events.proto

Write-Host "All client stubs refreshed."
