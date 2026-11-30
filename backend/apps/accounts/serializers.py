from django.conf import settings
from django.contrib.auth import password_validation
from django.db import transaction
from rest_framework import serializers

from .models import Club, Membership, User
from .validators import CleanCharField


class UserSerializer(serializers.ModelSerializer):
    club = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "email", "full_name", "role", "club"]
        read_only_fields = fields

    def get_club(self, obj):
        club = getattr(obj, "club", None) if obj.role == User.Role.CLUB else None
        return {"id": club.id, "name": club.name} if club else None


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(max_length=128, trim_whitespace=False)
    role = serializers.ChoiceField(choices=User.Role.choices)
    remember = serializers.BooleanField(default=False)


class RegisterSerializer(serializers.Serializer):
    # Only students and clubs can sign up. "admin" is not an allowed choice, so
    # nobody can self-register with elevated privileges (A01 / A04).
    SIGNUP_ROLES = [(User.Role.STUDENT, "Student"), (User.Role.CLUB, "Club")]

    role = serializers.ChoiceField(choices=SIGNUP_ROLES, default=User.Role.STUDENT)
    full_name = CleanCharField(min_length=2, max_length=120)
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(min_length=10, max_length=128, trim_whitespace=False)
    club_name = CleanCharField(min_length=3, max_length=120, required=False, allow_blank=True)
    club_description = CleanCharField(max_length=500, required=False, allow_blank=True)

    def validate_club_name(self, value):
        if value and Club.objects.filter(name__iexact=value).exists():
            raise serializers.ValidationError("A club with this name already exists.")
        return value

    def validate_email(self, value):
        value = value.strip().lower()
        domain = value.rsplit("@", 1)[-1]
        if settings.ALLOWED_EMAIL_DOMAINS and domain not in settings.ALLOWED_EMAIL_DOMAINS:
            allowed = ", ".join("@" + d for d in settings.ALLOWED_EMAIL_DOMAINS)
            raise serializers.ValidationError(f"Use your university e-mail ({allowed}).")
        return value

    def validate(self, attrs):
        if attrs.get("role") == User.Role.CLUB and not attrs.get("club_name"):
            raise serializers.ValidationError({"club_name": "Club name is required."})
        candidate = User(email=attrs["email"], full_name=attrs["full_name"])
        password_validation.validate_password(attrs["password"], candidate)
        return attrs


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(max_length=128, trim_whitespace=False)
    new_password = serializers.CharField(min_length=10, max_length=128, trim_whitespace=False)

    def validate(self, attrs):
        user = self.context["request"].user
        if not user.check_password(attrs["current_password"]):
            raise serializers.ValidationError({"current_password": "Incorrect password."})
        password_validation.validate_password(attrs["new_password"], user)
        return attrs


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField(max_length=64)
    token = serializers.CharField(max_length=128)
    new_password = serializers.CharField(min_length=10, max_length=128, trim_whitespace=False)


# --- Club roster -----------------------------------------------------------

class MemberSerializer(serializers.ModelSerializer):
    user_id = serializers.IntegerField(source="user.id", read_only=True)
    full_name = serializers.CharField(source="user.full_name", read_only=True)
    email = serializers.CharField(source="user.email", read_only=True)

    class Meta:
        model = Membership
        fields = ["id", "user_id", "full_name", "email", "is_voting_member", "joined_at"]
        read_only_fields = ["id", "user_id", "full_name", "email", "joined_at"]


class AddMemberSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    is_voting_member = serializers.BooleanField(default=True)


# --- Admin -----------------------------------------------------------------

class AdminUserSerializer(serializers.ModelSerializer):
    club_name = serializers.SerializerMethodField()
    locked = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "email", "full_name", "role", "is_active", "date_joined",
                  "last_login", "club_name", "locked"]
        read_only_fields = ["id", "email", "role", "date_joined", "last_login", "club_name",
                            "locked"]

    def get_club_name(self, obj):
        club = getattr(obj, "club", None) if obj.role == User.Role.CLUB else None
        return club.name if club else None

    def get_locked(self, obj):
        return obj.email in self.context.get("locked_emails", set())


class AdminCreateUserSerializer(serializers.Serializer):
    full_name = CleanCharField(min_length=2, max_length=120)
    email = serializers.EmailField(max_length=254)
    role = serializers.ChoiceField(choices=User.Role.choices)
    password = serializers.CharField(min_length=10, max_length=128, trim_whitespace=False)
    club_name = CleanCharField(max_length=120, required=False, allow_blank=True)
    club_description = CleanCharField(max_length=500, required=False, allow_blank=True)

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this e-mail already exists.")
        return value

    def validate(self, attrs):
        if attrs["role"] == User.Role.CLUB:
            name = attrs.get("club_name", "")
            if not name:
                raise serializers.ValidationError({"club_name": "Club name is required."})
            if Club.objects.filter(name__iexact=name).exists():
                raise serializers.ValidationError({"club_name": "Club name already taken."})
        candidate = User(email=attrs["email"], full_name=attrs["full_name"])
        password_validation.validate_password(attrs["password"], candidate)
        return attrs

    @transaction.atomic
    def create(self, validated):
        user = User.objects.create_user(
            email=validated["email"], password=validated["password"],
            full_name=validated["full_name"], role=validated["role"],
        )
        if user.role == User.Role.CLUB:
            Club.objects.create(
                account=user, name=validated["club_name"],
                description=validated.get("club_description", ""),
            )
        return user
