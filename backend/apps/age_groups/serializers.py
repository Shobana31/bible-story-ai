from rest_framework import serializers

from .models import AgeGroup


class AgeGroupSerializer(serializers.ModelSerializer):
    class Meta:
        model = AgeGroup
        fields = [
            "code",
            "label",
            "min_age",
            "max_age",
            "default_reading_level",
            "max_sentence_words",
            "guidance",
        ]
