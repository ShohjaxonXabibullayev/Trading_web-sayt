from rest_framework import serializers
from .models import Challenge, TradingAccount

class ChallengeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Challenge
        fields = ['id', 'name', 'price', 'balance', 'rules', 'is_active']
        read_only_fields = fields


class TradingAccountSerializer(serializers.ModelSerializer):
    challenge = ChallengeSerializer(read_only=True)
    
    class Meta:
        model = TradingAccount
        fields = ['id', 'challenge', 'mybox_login', 'mybox_password', 'mybox_server', 'status', 'created_at']
        read_only_fields = fields
