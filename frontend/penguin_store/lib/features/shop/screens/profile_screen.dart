
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';

import 'package:penguin_store/core/services/api_error_handler.dart';
import 'package:penguin_store/core/widgets/animated_widgets.dart';
import 'package:penguin_store/features/shop/providers/auth_provider.dart';
import 'package:penguin_store/features/shop/providers/cart_provider.dart';
import 'package:penguin_store/features/shop/screens/auth_screen.dart';
import 'package:penguin_store/features/shop/screens/legal_screens.dart';
import 'package:penguin_store/core/providers/voice_provider.dart';
import 'package:penguin_store/helpers/theme_provider.dart';

class ProfileScreen extends StatelessWidget {
  const ProfileScreen({super.key});

  void _openLogin(BuildContext context) {
    Navigator.push(
      context,
      MaterialPageRoute(
        builder: (_) => const AuthScreen(),
      ),
    );
  }

  void _openOrders(BuildContext context, String? email) {
    context.push(
      Uri(
        path: '/orders',
        queryParameters: {'email': email ?? ''},
      ).toString(),
    );
  }

  void _openNotifications(BuildContext context, String? email) {
    context.push(
      Uri(
        path: '/notifications',
        queryParameters: {'email': email ?? ''},
      ).toString(),
    );
  }

  Future<void> _logout(BuildContext context) async {
    final confirm = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Log Out'),
        content: const Text(
          'Are you sure you want to log out of Penguin Store?',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(dialogContext, true),
            child: const Text('Log Out'),
          ),
        ],
      ),
    );

    if (confirm != true || !context.mounted) return;

    await context.read<AuthProvider>().logout();

    if (context.mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Successfully logged out'),
        ),
      );
    }
  }

  Future<void> _confirmDeleteAccount(BuildContext context) async {
    final auth = context.read<AuthProvider>();
    final cart = context.read<CartProvider>();
    final passController = TextEditingController();
    bool obscure = true;

    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => StatefulBuilder(
        builder: (ctx, setModalState) => AlertDialog(
          title: const Text('Delete Account Permanently?'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text(
                'This permanently removes your Penguin Store account, saved addresses, '
                'wishlist, cart items, and reviews. Enter your password to confirm.',
                style: TextStyle(fontSize: 12.5, height: 1.4),
              ),
              const SizedBox(height: 12),
              TextField(
                controller: passController,
                obscureText: obscure,
                decoration: InputDecoration(
                  labelText: 'Confirm Password',
                  suffixIcon: IconButton(
                    icon: Icon(obscure ? Icons.visibility : Icons.visibility_off),
                    onPressed: () => setModalState(() => obscure = !obscure),
                  ),
                ),
              ),
            ],
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(dialogContext, false),
              child: const Text('Cancel'),
            ),
            FilledButton(
              style: FilledButton.styleFrom(backgroundColor: Colors.redAccent),
              onPressed: () => Navigator.pop(dialogContext, true),
              child: const Text('Delete Forever'),
            ),
          ],
        ),
      ),
    );

    final password = passController.text;
    passController.dispose();

    if (confirmed != true || password.isEmpty || !context.mounted) return;

    final err = await auth.deleteAccount(password);
    if (!context.mounted) return;

    if (err == null) {
      cart.clear();
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Your Penguin Store account has been permanently deleted.'),
        ),
      );
    } else {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(ApiErrorHandler.sanitize(err, fallback: err)),
          backgroundColor: Theme.of(context).colorScheme.error,
        ),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final auth = context.watch<AuthProvider>();
    final themeProvider = context.watch<ThemeProvider>();
    final voice = context.watch<VoiceProvider>();

    final isDark = theme.brightness == Brightness.dark;
    final color = theme.primaryColor;
    final email = auth.userEmail;

    return Scaffold(
      backgroundColor: theme.scaffoldBackgroundColor,
      appBar: AppBar(
        automaticallyImplyLeading: false,
        centerTitle: true,
        title: const Text(
          'My Dashboard',
          style: TextStyle(
            fontSize: 18,
            fontWeight: FontWeight.w700,
          ),
        ),
        actions: [
          IconButton(
            tooltip: 'Notifications',
            onPressed: () => _openNotifications(context, email),
            icon: const Icon(Icons.notifications_none_rounded),
          ),
          const SizedBox(width: 6),
        ],
      ),
      body: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 900),
          child: ListView(
            padding: const EdgeInsets.fromLTRB(14, 12, 14, 30),
            children: [
              FadeSlideIn(
                child: Container(
                  padding: const EdgeInsets.all(18),
                  decoration: BoxDecoration(
                    gradient: LinearGradient(
                      colors: isDark
                          ? [
                              color.withValues(alpha: 0.16),
                              theme.colorScheme.surface,
                            ]
                          : [
                              const Color(0xFFEAF4FF),
                              theme.colorScheme.surface,
                            ],
                      begin: Alignment.topLeft,
                      end: Alignment.bottomRight,
                    ),
                    borderRadius: BorderRadius.circular(18),
                    border: Border.all(
                      color: color.withValues(alpha: 0.18),
                    ),
                    boxShadow: [
                      BoxShadow(
                        color: color.withValues(alpha: 0.06),
                        blurRadius: 12,
                        offset: const Offset(0, 4),
                      ),
                    ],
                  ),
                  child: Row(
                    children: [
                      PenguinAccountAvatar(
                        size: 62,
                        isAuthenticated: auth.isAuthenticated,
                        isAdmin: auth.isAdmin,
                        email: email,
                      ),
                      const SizedBox(width: 15),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              auth.isAuthenticated
                                  ? 'Welcome Back!'
                                  : 'Welcome to Penguin Store',
                              style: const TextStyle(
                                fontSize: 16,
                                fontWeight: FontWeight.w800,
                              ),
                            ),
                            const SizedBox(height: 4),
                            Text(
                              auth.isAuthenticated
                                  ? (email ?? 'Signed in')
                                  : 'Sign in to manage orders, 3D & cart',
                              maxLines: 2,
                              overflow: TextOverflow.ellipsis,
                              style: TextStyle(
                                fontSize: 11.5,
                                color: theme.colorScheme.onSurfaceVariant,
                              ),
                            ),
                            if (auth.isAuthenticated) ...[
                              const SizedBox(height: 6),
                              Container(
                                padding: const EdgeInsets.symmetric(
                                  horizontal: 9,
                                  vertical: 3,
                                ),
                                decoration: BoxDecoration(
                                  color: color.withValues(alpha: 0.12),
                                  borderRadius: BorderRadius.circular(20),
                                ),
                                child: Row(
                                  mainAxisSize: MainAxisSize.min,
                                  children: [
                                    Icon(
                                      auth.isAdmin
                                          ? Icons.verified_user_rounded
                                          : Icons.check_circle_outline_rounded,
                                      size: 12,
                                      color: color,
                                    ),
                                    const SizedBox(width: 4),
                                    Text(
                                      auth.isAdmin
                                          ? 'Verified Administrator'
                                          : 'Verified Member',
                                      style: TextStyle(
                                        color: color,
                                        fontSize: 10.5,
                                        fontWeight: FontWeight.w700,
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                            ],
                          ],
                        ),
                      ),
                      if (!auth.isAuthenticated)
                        IconButton.filledTonal(
                          tooltip: 'Log In or Register',
                          onPressed: () => _openLogin(context),
                          icon: const Icon(Icons.login_rounded),
                        ),
                    ],
                  ),
                ),
              ),
              if (!auth.isAuthenticated) ...[
                const SizedBox(height: 12),
                SizedBox(
                  width: double.infinity,
                  child: FilledButton.icon(
                    onPressed: () => _openLogin(context),
                    icon: const Icon(Icons.login, size: 18),
                    label: const Text('LOG IN / REGISTER'),
                  ),
                ),
              ],
              const SizedBox(height: 18),

              LayoutBuilder(
                builder: (context, constraints) {
                  final width = constraints.maxWidth;
                  final spacing = 12.0;
                  final cardWidth = (width - spacing) / 2;

                  return Wrap(
                    spacing: spacing,
                    runSpacing: spacing,
                    children: [
                      SizedBox(
                        width: cardWidth,
                        child: _DashboardCard(
                          icon: Icons.local_shipping_outlined,
                          title: 'My Orders',
                          subtitle: 'Track & view orders',
                          color: const Color(0xFF00ACC1),
                          onTap: () => _openOrders(context, email),
                        ),
                      ),
                      SizedBox(
                        width: cardWidth,
                        child: _DashboardCard(
                          icon: Icons.smart_toy_outlined,
                          title: 'CTRL-X Agent',
                          subtitle: 'AI order assistance',
                          color: const Color(0xFF8E63D9),
                          onTap: () => context.push('/ctrlx'),
                        ),
                      ),
                      SizedBox(
                        width: cardWidth,
                        child: _DashboardCard(
                          icon: Icons.shopping_bag_outlined,
                          title: 'My Cart',
                          subtitle: 'Shopping basket',
                          color: const Color(0xFFEB9A21),
                          onTap: () => context.go('/cart'),
                        ),
                      ),
                      SizedBox(
                        width: cardWidth,
                        child: _DashboardCard(
                          icon: Icons.notifications_none_rounded,
                          title: 'Notifications',
                          subtitle: 'Order updates',
                          color: const Color(0xFF23A56A),
                          onTap: () => _openNotifications(context, email),
                        ),
                      ),
                    ],
                  );
                },
              ),

              const SizedBox(height: 19),

              _SectionCard(
                theme: theme,
                children: [
                  _ProfileTile(
                    icon: Icons.receipt_long_outlined,
                    title: 'Order History & Tracking',
                    subtitle: 'View orders and tracking information',
                    onTap: () => _openOrders(context, email),
                  ),
                  _ProfileTile(
                    icon: Icons.favorite_border_rounded,
                    title: 'My Wishlist',
                    subtitle: 'Saved products synced across your account',
                    onTap: () => context.push('/wishlist'),
                  ),
                  _ProfileTile(
                    icon: Icons.location_on_outlined,
                    title: 'Saved Addresses',
                    subtitle: 'Manage shipping addresses for fast checkout',
                    onTap: () => context.push('/addresses'),
                  ),
                  _ProfileTile(
                    icon: Icons.auto_awesome_outlined,
                    title: 'Ask CTRL-X About Your Order',
                    subtitle: 'Get AI assistance with order details',
                    onTap: () => context.push('/ctrlx'),
                  ),
                  _ProfileTile(
                    icon: Icons.workspace_premium_outlined,
                    title: 'Penguin Pro',
                    subtitle: 'Membership perks and billing',
                    onTap: () => context.push('/premium'),
                  ),
                  _ProfileTile(
                    icon: Icons.hub_outlined,
                    title: 'MCP Agent Hub',
                    subtitle: 'API keys, plans and live tool calls',
                    onTap: () => context.push('/mcp-hub'),
                  ),
                  _ProfileTile(
                    icon: Icons.grid_view_rounded,
                    title: 'Discover Products',
                    subtitle: 'Explore products and categories',
                    onTap: () => context.go('/discover'),
                  ),
                ],
              ),

              const SizedBox(height: 16),

              Text(
                'Account & Support',
                style: TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.w700,
                  color: theme.colorScheme.onSurface,
                ),
              ),
              const SizedBox(height: 10),

              _SectionCard(
                theme: theme,
                children: [
                  _ProfileTile(
                    icon: Icons.person_outline_rounded,
                    title: 'Account Information',
                    subtitle: auth.isAuthenticated
                        ? (email ?? 'Signed in')
                        : 'Log in to access your account',
                    onTap: () {
                      if (!auth.isAuthenticated) {
                        _openLogin(context);
                      } else {
                        showDialog<void>(
                          context: context,
                          builder: (dialogContext) => AlertDialog(
                            title: const Text('Account Information'),
                            content: Column(
                              mainAxisSize: MainAxisSize.min,
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                const Text(
                                  'Email Address',
                                  style: TextStyle(
                                    fontWeight: FontWeight.w700,
                                  ),
                                ),
                                const SizedBox(height: 6),
                                SelectableText(email ?? 'Not available'),
                                const SizedBox(height: 12),
                                Text(
                                  auth.isAdmin
                                      ? 'Role: Administrator'
                                      : 'Role: Customer',
                                ),
                              ],
                            ),
                            actions: [
                              TextButton(
                                onPressed: () =>
                                    Navigator.pop(dialogContext),
                                child: const Text('Close'),
                              ),
                            ],
                          ),
                        );
                      }
                    },
                  ),
                  _ProfileTile(
                    icon: Icons.help_outline_rounded,
                    title: 'FAQ & Support',
                    subtitle: 'Help center and frequently asked questions',
                    onTap: () => context.go('/support'),
                  ),
                  _ProfileTile(
                    icon: Icons.support_agent_rounded,
                    title: 'AI Customer Support',
                    subtitle: 'Chat with CTRL-X assistant',
                    onTap: () => context.push('/ctrlx'),
                  ),
                ],
              ),

              const SizedBox(height: 16),

              Text(
                'Preferences',
                style: TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.w700,
                  color: theme.colorScheme.onSurface,
                ),
              ),
              const SizedBox(height: 10),

              Container(
                decoration: BoxDecoration(
                  color: theme.colorScheme.surface,
                  borderRadius: BorderRadius.circular(13),
                  border: Border.all(
                    color: theme.dividerColor.withOpacity(0.16),
                  ),
                ),
                child: SwitchListTile(
                  secondary: Container(
                    width: 42,
                    height: 42,
                    decoration: BoxDecoration(
                      color: color.withOpacity(0.09),
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: Icon(
                      isDark
                          ? Icons.dark_mode_outlined
                          : Icons.light_mode_outlined,
                      color: color,
                      size: 22,
                    ),
                  ),
                  title: const Text(
                    'Dark Mode',
                    style: TextStyle(
                      fontSize: 13,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  subtitle: const Text(
                    'Customize app appearance',
                    style: TextStyle(fontSize: 11),
                  ),
                  value: themeProvider.isDarkMode,
                  activeColor: color,
                  onChanged: (value) {
                    themeProvider.setTheme(
                      value ? ThemeMode.dark : ThemeMode.light,
                    );
                  },
                ),
              ),

              const SizedBox(height: 16),
              Text(
                'Voice & Audio Intelligence',
                style: TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.w700,
                  color: theme.colorScheme.onSurface,
                ),
              ),
              const SizedBox(height: 10),
              _SectionCard(
                theme: theme,
                children: [
                  SwitchListTile(
                    secondary: Icon(Icons.volume_up_rounded, color: color),
                    title: const Text(
                      'Voice Control',
                      style: TextStyle(
                        fontSize: 13,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    subtitle: const Text(
                      'Enable spoken shopping feedback & voice receipts',
                      style: TextStyle(fontSize: 11),
                    ),
                    value: voice.voiceEnabled,
                    activeThumbColor: color,
                    onChanged: voice.setVoiceEnabled,
                  ),
                  SwitchListTile(
                    secondary: Icon(Icons.receipt_long_rounded, color: color),
                    title: const Text(
                      'Auto-Speak Order Confirmation',
                      style: TextStyle(
                        fontSize: 13,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    subtitle: const Text(
                      'Read Order ID and paid amount after checkout',
                      style: TextStyle(fontSize: 11),
                    ),
                    value: voice.autoSpeakOrderConfirmation,
                    activeThumbColor: color,
                    onChanged: voice.setAutoSpeakOrderConfirmation,
                  ),
                  SwitchListTile(
                    secondary: Icon(Icons.record_voice_over_rounded, color: color),
                    title: const Text(
                      'Auto-Speak CTRL-X Replies',
                      style: TextStyle(
                        fontSize: 13,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    subtitle: const Text(
                      'Automatically read AI shopping recommendations',
                      style: TextStyle(fontSize: 11),
                    ),
                    value: voice.autoSpeakCtrlX,
                    activeThumbColor: color,
                    onChanged: voice.setAutoSpeakCtrlX,
                  ),
                  Padding(
                    padding: const EdgeInsets.fromLTRB(16, 8, 16, 12),
                    child: Row(
                      children: [
                        Icon(Icons.speed_rounded, color: color, size: 22),
                        const SizedBox(width: 14),
                        const Expanded(
                          child: Text(
                            'Speech Rate',
                            style: TextStyle(
                              fontSize: 13,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                        ),
                        SegmentedButton<String>(
                          showSelectedIcon: false,
                          segments: const [
                            ButtonSegment(value: 'Slow', label: Text('Slow')),
                            ButtonSegment(value: 'Normal', label: Text('Normal')),
                            ButtonSegment(value: 'Fast', label: Text('Fast')),
                          ],
                          selected: {voice.speechRatePreset},
                          onSelectionChanged: (sel) {
                            if (sel.isNotEmpty) {
                              voice.setSpeechRatePreset(sel.first);
                            }
                          },
                        ),
                      ],
                    ),
                  ),
                  Padding(
                    padding: const EdgeInsets.fromLTRB(16, 0, 16, 12),
                    child: SizedBox(
                      width: double.infinity,
                      child: FilledButton.tonalIcon(
                        onPressed: voice.isSpeaking
                            ? voice.stopSpeaking
                            : voice.testVoice,
                        icon: Icon(
                          voice.isSpeaking
                              ? Icons.stop_rounded
                              : Icons.play_arrow_rounded,
                          size: 18,
                        ),
                        label: Text(
                          voice.isSpeaking
                              ? 'Stop Test Audio'
                              : 'Test Spoken Voice Audio',
                        ),
                      ),
                    ),
                  ),
                ],
              ),

              if (auth.isAdmin) ...[
                const SizedBox(height: 16),
                Text(
                  'Administration',
                  style: TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.w700,
                    color: theme.colorScheme.onSurface,
                  ),
                ),
                const SizedBox(height: 10),
                _SectionCard(
                  theme: theme,
                  children: [
                    _ProfileTile(
                      icon: Icons.admin_panel_settings_rounded,
                      title: 'Admin Studio',
                      subtitle: 'Unified product & 3D GLB studio, reviews, and FYP metrics',
                      onTap: () => context.push('/admin'),
                    ),
                  ],
                ),
              ],

              const SizedBox(height: 18),
              Text(
                'Legal & Privacy',
                style: TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.w700,
                  color: theme.colorScheme.onSurface,
                ),
              ),
              const SizedBox(height: 10),
              _SectionCard(
                theme: theme,
                children: [
                  _ProfileTile(
                    icon: Icons.privacy_tip_outlined,
                    title: 'Privacy Policy',
                    subtitle: 'How Penguin Store protects & secures your data',
                    onTap: () => Navigator.push(
                      context,
                      MaterialPageRoute(
                        builder: (_) => const LegalDocumentScreen(isPrivacyPolicy: true),
                      ),
                    ),
                  ),
                  _ProfileTile(
                    icon: Icons.gavel_outlined,
                    title: 'Terms of Service',
                    subtitle: 'Storefront usage, returns, and 3D showcase terms',
                    onTap: () => Navigator.push(
                      context,
                      MaterialPageRoute(
                        builder: (_) => const LegalDocumentScreen(isPrivacyPolicy: false),
                      ),
                    ),
                  ),
                ],
              ),

              if (auth.isAuthenticated) ...[
                const SizedBox(height: 20),
                OutlinedButton.icon(
                  onPressed: () => _logout(context),
                  icon: const Icon(Icons.logout),
                  label: const Text('Log Out'),
                  style: OutlinedButton.styleFrom(
                    foregroundColor: theme.colorScheme.error,
                    padding: const EdgeInsets.symmetric(vertical: 14),
                    side: BorderSide(
                      color: theme.colorScheme.error.withOpacity(0.4),
                    ),
                  ),
                ),
                if (!auth.isAdmin) ...[
                  const SizedBox(height: 10),
                  TextButton.icon(
                    onPressed: () => _confirmDeleteAccount(context),
                    icon: const Icon(Icons.delete_forever_outlined, size: 18),
                    label: const Text('Delete My Account'),
                    style: TextButton.styleFrom(
                      foregroundColor: theme.colorScheme.error,
                    ),
                  ),
                ],
              ],

              const SizedBox(height: 20),
              Center(
                child: Text(
                  'Penguin Store',
                  style: TextStyle(
                    color: theme.colorScheme.onSurfaceVariant,
                    fontSize: 11,
                    fontWeight: FontWeight.w500,
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _DashboardCard extends StatelessWidget {
  final IconData icon;
  final String title;
  final String subtitle;
  final Color color;
  final VoidCallback onTap;

  const _DashboardCard({
    required this.icon,
    required this.title,
    required this.subtitle,
    required this.color,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Material(
      color: theme.colorScheme.surface,
      borderRadius: BorderRadius.circular(13),
      child: InkWell(
        borderRadius: BorderRadius.circular(13),
        onTap: onTap,
        child: Container(
          constraints: const BoxConstraints(minHeight: 112),
          padding: const EdgeInsets.all(12),
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(13),
            border: Border.all(
              color: theme.dividerColor.withOpacity(0.16),
            ),
          ),
          child: Row(
            children: [
              Container(
                width: 43,
                height: 43,
                decoration: BoxDecoration(
                  color: color.withOpacity(0.11),
                  borderRadius: BorderRadius.circular(11),
                ),
                child: Icon(icon, color: color, size: 23),
              ),
              const SizedBox(width: 9),
              Expanded(
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      title,
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(
                        fontSize: 12,
                        fontWeight: FontWeight.w700,
                        color: theme.colorScheme.onSurface,
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      subtitle,
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(
                        fontSize: 10,
                        height: 1.3,
                        color: theme.colorScheme.onSurfaceVariant,
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _SectionCard extends StatelessWidget {
  final ThemeData theme;
  final List<Widget> children;

  const _SectionCard({
    required this.theme,
    required this.children,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: BoxDecoration(
        color: theme.colorScheme.surface,
        borderRadius: BorderRadius.circular(13),
        border: Border.all(
          color: theme.dividerColor.withOpacity(0.16),
        ),
      ),
      child: Column(
        children: [
          for (int i = 0; i < children.length; i++) ...[
            children[i],
            if (i < children.length - 1)
              Divider(
                height: 1,
                indent: 65,
                color: theme.dividerColor.withOpacity(0.16),
              ),
          ],
        ],
      ),
    );
  }
}

class _ProfileTile extends StatelessWidget {
  final IconData icon;
  final String title;
  final String subtitle;
  final VoidCallback onTap;

  const _ProfileTile({
    required this.icon,
    required this.title,
    required this.subtitle,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return ListTile(
      onTap: onTap,
      contentPadding: const EdgeInsets.symmetric(
        horizontal: 12,
        vertical: 5,
      ),
      leading: Container(
        width: 42,
        height: 42,
        decoration: BoxDecoration(
          color: theme.primaryColor.withOpacity(0.09),
          borderRadius: BorderRadius.circular(10),
        ),
        child: Icon(
          icon,
          color: theme.primaryColor,
          size: 22,
        ),
      ),
      title: Text(
        title,
        style: TextStyle(
          fontSize: 13,
          fontWeight: FontWeight.w700,
          color: theme.colorScheme.onSurface,
        ),
      ),
      subtitle: Text(
        subtitle,
        maxLines: 2,
        overflow: TextOverflow.ellipsis,
        style: TextStyle(
          fontSize: 11,
          color: theme.colorScheme.onSurfaceVariant,
        ),
      ),
      trailing: const Icon(
        Icons.chevron_right_rounded,
        size: 20,
      ),
    );
  }
}
