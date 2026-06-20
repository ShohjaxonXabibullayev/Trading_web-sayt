from rest_framework import serializers
from .models import Competition, CompetitionRegistration
from trading.serializers import ChallengeSerializer


class CompetitionListSerializer(serializers.ModelSerializer):
    """
    Musobaqalar ro'yxati uchun — qisqa ma'lumot.
    """
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    participants_count = serializers.IntegerField(
        source='current_participants_count', read_only=True
    )
    class Meta:
        model = Competition
        fields = [
            'id',
            'title',
            'status',
            'status_display',
            'start_date',
            'end_date',
            'prize_pool',
            'participants_count',
            'is_active',
        ]


class CompetitionDetailSerializer(serializers.ModelSerializer):
    """
    Musobaqa batafsil sahifasi uchun — to'liq ma'lumot qoidalar bilan.
    """
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    participants_count = serializers.IntegerField(
        source='current_participants_count', read_only=True
    )
    challenges = ChallengeSerializer(many=True, read_only=True)

    class Meta:
        model = Competition
        fields = [
            'id',
            'title',
            'description',
            'rules',
            'status',
            'status_display',
            'start_date',
            'end_date',
            'challenges',
            'prize_pool',
            'participants_count',
            'is_active',
            'created_at',
        ]


class MyRegistrationSerializer(serializers.ModelSerializer):
    """
    Foydalanuvchining o'zining musobaqa qatnashishlari.
    """
    competition = CompetitionListSerializer(read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    challenge = ChallengeSerializer(read_only=True)

    class Meta:
        model = CompetitionRegistration
        fields = [
            'id',
            'competition',
            'challenge',
            'status',
            'status_display',
            'registered_at',
        ]
