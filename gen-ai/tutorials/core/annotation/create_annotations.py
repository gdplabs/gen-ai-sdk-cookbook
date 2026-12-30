"""Create Annotations: build an AnnotationCollection from bounding boxes and polygons.

References:
    [1] https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/core/annotation#create-annotations
"""

from gllm_core.schema.multimodal import Annotation, AnnotationCollection, AnnotationRegion


def main():
    """Create annotations and print them."""
    annotations = AnnotationCollection(
        [
            Annotation.from_bounding_box((10, 20, 110, 60), "text", type="ocr", content="Hello", confidence=0.98),
            Annotation.from_bounding_box((15, 80, 90, 120), "logo", type="detection", content="ACME", confidence=0.87),
            Annotation(
                class_name="text",
                type="ocr",
                content="World",
                regions=[
                    AnnotationRegion(polygon=[(0.1, 0.5), (0.4, 0.5), (0.4, 0.6)], coordinate_space="normalized")
                ],
            ),
        ]
    )
    for annotation in annotations:
        print(f"{annotation.class_name}: {annotation.content}")


if __name__ == "__main__":
    main()
