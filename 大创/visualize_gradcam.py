import torch
import torch.nn.functional as F
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path

class GradCAM:
    def __init__(self, model, target_layer):
        self.model = model
        self.target_layer = target_layer
        self.gradients = None
        self.activations = None

        target_layer.register_forward_hook(self._save_activation)
        target_layer.register_full_backward_hook(self._save_gradient)

    def _save_activation(self, module, input, output):
        self.activations = output.detach()

    def _save_gradient(self, module, grad_input, grad_output):
        self.gradients = grad_output[0].detach()

    def generate(self, x, class_idx=None):
        self.model.eval()
        with torch.enable_grad():
            output = self.model(x)
            logits = output[0] if isinstance(output, tuple) else output

            if class_idx is None:
                class_idx = int(logits.argmax(dim=1).item())
            elif isinstance(class_idx, torch.Tensor):
                class_idx = int(class_idx.item())
            else:
                class_idx = int(class_idx)

            self.model.zero_grad(set_to_none=True)
            target = logits[0, class_idx]
            target.backward()

        weights = self.gradients.mean(dim=-1, keepdim=True)
        cam = (weights * self.activations).sum(dim=1, keepdim=True)
        cam = F.relu(cam)
        cam = F.interpolate(cam, size=x.shape[-1], mode='linear', align_corners=False)
        cam = cam - cam.min()
        cam = cam / (cam.max() + 1e-8)

        return cam.squeeze().cpu().numpy()

def visualize_gradcam(model, dataloader, output_dir='./outputs/gradcam', num_samples=10):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    device = next(model.parameters()).device
    target_layer = None

    for name, module in model.named_modules():
        if 'stage3' in name and 'conv' in name:
            target_layer = module
            break

    if target_layer is None:
        print("Warning: Could not find target layer, using last conv layer")
        for module in model.modules():
            if isinstance(module, torch.nn.Conv1d):
                target_layer = module

    gradcam = GradCAM(model, target_layer)

    model.eval()
    samples_processed = 0

    for batch_idx, (data, labels) in enumerate(dataloader):
        if samples_processed >= num_samples:
            break

        data = data.to(device)
        cam = gradcam.generate(data[:1], class_idx=labels[0].item())

        fig, axes = plt.subplots(4, 1, figsize=(12, 8))

        for i, ax in enumerate(axes[:3]):
            ax.plot(data[0, i].detach().cpu().numpy(), alpha=0.7, label=f'Channel {i}')
            ax.set_ylabel(f'Ch{i}')
            ax.legend()

        axes[3].imshow(cam[np.newaxis, :], aspect='auto', cmap='jet', alpha=0.8)
        axes[3].set_ylabel('Grad-CAM')
        axes[3].set_xlabel('Time')

        plt.suptitle(f'Sample {samples_processed} - Label: {labels[0].item()}')
        plt.tight_layout()
        plt.savefig(output_dir / f'gradcam_{samples_processed}.png', dpi=150)
        plt.close()

        samples_processed += 1

    print(f"Grad-CAM visualizations saved to {output_dir}")

if __name__ == '__main__':
    import argparse
    from DMC_Net_experiments import load_data, build_model

    parser = argparse.ArgumentParser()
    parser.add_argument('--checkpoint', type=str, required=True)
    parser.add_argument('--dataset', type=str, default='sisfall')
    parser.add_argument('--data-root', type=str, default='./data')
    parser.add_argument('--num-samples', type=int, default=10)
    parser.add_argument('--output-dir', type=str, default='./outputs/gradcam')
    args = parser.parse_args()

    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')

    _, val_loader, _ = load_data(args.dataset, args.data_root, batch_size=1, num_workers=0)

    model = build_model('amsv2', input_channels=3, num_classes=2).to(device)
    checkpoint = torch.load(args.checkpoint, map_location=device)
    model.load_state_dict(checkpoint['model_state_dict'])

    visualize_gradcam(model, val_loader, args.output_dir, args.num_samples)
