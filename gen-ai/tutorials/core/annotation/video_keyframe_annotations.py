"""Annotations on Video Keyframes: attach annotations to a Keyframe.

References:
    [1] https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/core/annotation#annotations-on-video-keyframes
"""

from gllm_core.schema.multimodal import Annotation, AnnotationCollection, Keyframe

annotations = AnnotationCollection([Annotation.from_bounding_box((10, 20, 110, 60), "text", type="ocr")])


def main():
    """Attach an AnnotationCollection to a keyframe."""
    keyframe = Keyframe(time_offset=1.5, annotations=annotations)
    print(type(keyframe.annotations).__name__)  # AnnotationCollection


if __name__ == "__main__":
    main()
