"""Group, Map, and Aggregate: transform an AnnotationCollection.

References:
    [1] https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/core/annotation#group-map-and-aggregate
"""

from gllm_core.schema.multimodal import Annotation, AnnotationCollection, AnnotationRegion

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


def main():
    """Group, relabel, and merge annotations."""
    by_class = annotations.group_by("class_name")
    print({name: [item.content for item in group] for name, group in by_class.items()})
    # {'text': ['Hello', 'World'], 'logo': ['ACME']}

    relabelled = annotations.map_field("class_name", {"logo": "brand"})
    print([item.class_name for item in relabelled])

    line = by_class["text"].aggregate(
        {
            "class_name": lambda group: group[0].class_name,
            "type": lambda group: group[0].type,
            "content": lambda group: " ".join(item.content for item in group),
        }
    )
    print(line.content)  # Hello World


if __name__ == "__main__":
    main()
