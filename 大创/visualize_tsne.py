import torch
import numpy as np
import matplotlib.pyplot as plt
from sklearn.manifold import TSNE
from pathlib import Path

def extract_features(model, dataloader, device):
    model.eval()
    features_list = []
    labels_list = []

    with torch.no_grad():
        for data, labels in dataloader:
            data = data.to(device)

            if hasattr(model, 'extract_features'):
                features = model.extract_features(data)
            else:
                features = model(data)
                if isinstance(features, tuple):
                    features = features[0]

            features_list.append(features.cpu().numpy())
            labels_list.append(labels.numpy())

    features = np.concatenate(features_list, axis=0)
    labels = np.concatenate(labels_list, axis=0)

    return features, labels

def visualize_tsne(model, dataloader, output_dir='./outputs/tsne', perplexity=30):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    device = next(model.parameters()).device

    print("Extracting features...")
    features, labels = extract_features(model, dataloader, device)

    print(f"Running t-SNE on {features.shape[0]} samples...")
    tsne = TSNE(n_components=2, perplexity=perplexity, random_state=42, n_iter=1000)
    features_2d = tsne.fit_transform(features)

    plt.figure(figsize=(10, 8))
    scatter = plt.scatter(features_2d[:, 0], features_2d[:, 1], c=labels, cmap='viridis', alpha=0.6, s=20)
    plt.colorbar(scatter, label='Class')
    plt.title('t-SNE Visualization of Learned Features')
    plt.xlabel('t-SNE Component 1')
    plt.ylabel('t-SNE Component 2')
    plt.tight_layout()
    plt.savefig(output_dir / 'tsne_visualization.png', dpi=300)
    plt.close()

    class_names = ['ADL', 'Fall']
    plt.figure(figsize=(10, 8))
    for class_idx in np.unique(labels):
        mask = labels == class_idx
        plt.scatter(features_2d[mask, 0], features_2d[mask, 1],
                   label=class_names[class_idx], alpha=0.6, s=20)
    plt.legend()
    plt.title('t-SNE Visualization by Class')
    plt.xlabel('t-SNE Component 1')
    plt.ylabel('t-SNE Component 2')
    plt.tight_layout()
    plt.savefig(output_dir / 'tsne_by_class.png', dpi=300)
    plt.close()

    print(f"t-SNE visualizations saved to {output_dir}")

if __name__ == '__main__':
    import argparse
    from DMC_Net_experiments import load_data, build_model

    parser = argparse.ArgumentParser()
    parser.add_argument('--checkpoint', type=str, required=True)
    parser.add_argument('--dataset', type=str, default='sisfall')
    parser.add_argument('--data-root', type=str, default='./data')
    parser.add_argument('--batch-size', type=int, default=32)
    parser.add_argument('--perplexity', type=int, default=30)
    parser.add_argument('--output-dir', type=str, default='./outputs/tsne')
    args = parser.parse_args()

    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')

    _, val_loader, _ = load_data(args.dataset, args.data_root, batch_size=args.batch_size, num_workers=4)

    model = build_model('amsv2', input_channels=3, num_classes=2).to(device)
    checkpoint = torch.load(args.checkpoint, map_location=device)
    model.load_state_dict(checkpoint['model_state_dict'])

    visualize_tsne(model, val_loader, args.output_dir, args.perplexity)
