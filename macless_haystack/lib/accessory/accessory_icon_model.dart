import 'package:flutter/material.dart';

class AccessoryIconModel {
  /// The icons offered in the picker. The names follow the SF Symbols naming
  /// of the OpenHaystack export format. FindMyHaystack Studio offers the same
  /// ones: after a change here, run studio/tools/make_icons.py.
  static const List<String> icons = [
    'mappin', 'key.fill', 'backpack.fill', 'briefcase.fill', 'case.fill',
    'suitcase.fill', 'wallet.bifold.fill', 'creditcard.fill',
    'car.fill', 'bicycle', 'scooter', 'motorcycle.fill', 'skateboard.fill',
    'sailboat.fill', 'airplane', 'figure.walk',
    'hare.fill', 'figure.child', 'stroller.fill', 'teddybear.fill',
    'heart.fill', 'star.fill', 'house.fill', 'tent.fill',
    'laptopcomputer', 'headphones', 'camera.fill', 'gamecontroller.fill',
    'av.remote.fill', 'umbrella.fill', 'wrench.fill', 'guitars.fill',
    'soccerball', 'book.fill', 'gift.fill', 'shippingbox.fill',
    'globe', 'crown.fill', 'tortoise.fill', 'eye.fill',
  ];

  /// A mapping from the icon names to the material icons.
  ///
  /// If there is no exact match, a similar icon is used. Names stay here even
  /// if the picker no longer offers them, because stored tags may use them.
  static const iconMapping = {
    'mappin': Icons.place,
    'key.fill': Icons.vpn_key,
    'backpack.fill': Icons.backpack,
    'briefcase.fill': Icons.business_center,
    'latch.2.case.fill': Icons.business_center,
    'case.fill': Icons.work,
    'suitcase.fill': Icons.luggage,
    'wallet.bifold.fill': Icons.account_balance_wallet,
    'creditcard.fill': Icons.credit_card,
    'car.fill': Icons.directions_car,
    'bicycle': Icons.pedal_bike,
    'scooter': Icons.electric_scooter,
    'motorcycle.fill': Icons.two_wheeler,
    'skateboard.fill': Icons.skateboarding,
    'sailboat.fill': Icons.sailing,
    'airplane': Icons.flight,
    'figure.walk': Icons.directions_walk,
    'hare.fill': Icons.pets,
    'figure.child': Icons.child_care,
    'stroller.fill': Icons.stroller,
    'teddybear.fill': Icons.toys,
    'heart.fill': Icons.favorite,
    'star.fill': Icons.star,
    'house.fill': Icons.home,
    'tent.fill': Icons.cabin,
    'laptopcomputer': Icons.laptop_mac,
    'headphones': Icons.headphones,
    'camera.fill': Icons.photo_camera,
    'gamecontroller.fill': Icons.sports_esports,
    'av.remote.fill': Icons.settings_remote,
    'umbrella.fill': Icons.umbrella,
    'wrench.fill': Icons.build,
    'guitars.fill': Icons.music_note,
    'soccerball': Icons.sports_soccer,
    'book.fill': Icons.menu_book,
    'gift.fill': Icons.redeem,
    'shippingbox.fill': Icons.inventory_2,
    'globe': Icons.language,
    'crown.fill': Icons.school,
    'tortoise.fill': Icons.bug_report,
    'eye.fill': Icons.visibility,
  };

  /// What the icon shows, for screen readers.
  static const labels = {
    'mappin': 'Pin',
    'key.fill': 'Key',
    'backpack.fill': 'Backpack',
    'briefcase.fill': 'Briefcase',
    'case.fill': 'Bag',
    'suitcase.fill': 'Suitcase',
    'wallet.bifold.fill': 'Wallet',
    'creditcard.fill': 'Card',
    'car.fill': 'Car',
    'bicycle': 'Bicycle',
    'scooter': 'Scooter',
    'motorcycle.fill': 'Motorcycle',
    'skateboard.fill': 'Skateboard',
    'sailboat.fill': 'Boat',
    'airplane': 'Airplane',
    'figure.walk': 'Walk',
    'hare.fill': 'Pet',
    'figure.child': 'Child',
    'stroller.fill': 'Stroller',
    'teddybear.fill': 'Toy',
    'heart.fill': 'Heart',
    'star.fill': 'Star',
    'house.fill': 'House',
    'tent.fill': 'Cabin',
    'laptopcomputer': 'Laptop',
    'headphones': 'Headphones',
    'camera.fill': 'Camera',
    'gamecontroller.fill': 'Game controller',
    'av.remote.fill': 'Remote',
    'umbrella.fill': 'Umbrella',
    'wrench.fill': 'Tools',
    'guitars.fill': 'Music',
    'soccerball': 'Ball',
    'book.fill': 'Book',
    'gift.fill': 'Gift',
    'shippingbox.fill': 'Box',
    'globe': 'Globe',
    'crown.fill': 'School',
    'tortoise.fill': 'Bug',
    'eye.fill': 'Eye',
  };

  /// Looks up the equivalent material icon for the icon [iconName].
  static IconData? mapIcon(String iconName) {
    return iconMapping[iconName];
  }
}
